import json
import logging
from datetime import datetime, timedelta
from google.cloud import bigquery
import os

# Initialize BigQuery client
client = bigquery.Client()

def get_current_conditions():
    """
    Get current surf conditions from latest buoy data
    In production, this would call NOAA/buoy APIs
    For now, we'll use sample data
    """
    return {
        'pt_reyes_height': 4.5,
        'pt_reyes_period': 12,
        'pt_reyes_direction': 290,
        'sf_bar_height': 3.8,
        'sf_bar_period': 11,
        'sf_bar_direction': 275,
        'wind_category': 'offshore',
        'size_category': 'head_high',
        'tide_category': 'mid_ebb'
    }

def prepare_model_features(conditions, target_datetime=None):
    """
    Prepare features for model prediction
    """
    if target_datetime is None:
        target_datetime = datetime.now()
    
    # Map categorical values to numeric for model
    wind_quality_map = {
        'offshore': 5, 'glassy': 4, 'light': 3,
        'side': 2, 'variable': 2, 'onshore': 1
    }
    
    size_numeric_map = {
        'knee': 1, 'waist': 2, 'chest': 3, 'shoulder': 4,
        'head_high': 5, 'overhead': 6, 'double_overhead': 7
    }
    
    season_map = {
        12: 1, 1: 1, 2: 1,  # Winter
        3: 2, 4: 2, 5: 2,   # Spring  
        6: 3, 7: 3, 8: 3,   # Summer
        9: 4, 10: 4, 11: 4  # Fall
    }
    
    # Extract tide features
    tide_height = 1 if 'low' in conditions['tide_category'] else 2 if 'mid' in conditions['tide_category'] else 3
    tide_direction = 1 if 'ebb' in conditions['tide_category'] else 2 if 'flood' in conditions['tide_category'] else 0
    
    features = {
        'Month': target_datetime.month,
        'Day_of_Week': target_datetime.weekday(),
        'Season_Numeric': season_map.get(target_datetime.month, 0),
        'Size_Numeric': size_numeric_map.get(conditions['size_category'], 0),
        'Wind_Quality_Score': wind_quality_map.get(conditions['wind_category'], 0),
        'Tide_Height': tide_height,
        'Tide_Direction': tide_direction,
        'Pt_Reyes_Height': conditions.get('pt_reyes_height', 0),
        'Pt_Reyes_Period': conditions.get('pt_reyes_period', 0),
        'SF_Bar_Height': conditions.get('sf_bar_height', 0),
        'SF_Bar_Period': conditions.get('sf_bar_period', 0),
        'Pt_Reyes_Wave_Energy': (conditions.get('pt_reyes_height', 0) or 0) * (conditions.get('pt_reyes_period', 0) or 0),
        'SF_Bar_Wave_Energy': (conditions.get('sf_bar_height', 0) or 0) * (conditions.get('sf_bar_period', 0) or 0),
        'Hour_of_Day': target_datetime.hour,
        'Has_Pt_Reyes_Data': 1 if conditions.get('pt_reyes_height') else 0,
        'Has_SF_Bar_Data': 1 if conditions.get('sf_bar_height') else 0
    }
    
    return features

def predict_surf_quality(features):
    """
    Use BigQuery ML model to predict surf quality
    """
    # Use the current boosted tree model
    model_name = "jtokib.obsf_surf.surf_recommendation_classifier"
    
    # Build prediction query
    feature_values = []
    for key, value in features.items():
        feature_values.append(f"{value} AS {key}")
    
    query = f"""
    SELECT
      predicted_Worth_Going,
      predicted_Worth_Going_probs
    FROM
      ML.PREDICT(MODEL `{model_name}`,
        (SELECT {', '.join(feature_values)}))
    """
    
    try:
        query_job = client.query(query)
        results = query_job.result()
        
        for row in results:
            prediction = row['predicted_Worth_Going']
            probabilities = row['predicted_Worth_Going_probs']
            
            # Extract probability of "worth going" (class 1)
            prob_worth_going = 0.5  # Default
            if probabilities:
                # Parse the probability array
                import json
                if isinstance(probabilities, str):
                    prob_list = json.loads(probabilities)
                else:
                    prob_list = probabilities
                
                for prob in prob_list:
                    if str(prob['label']) == '1':
                        prob_worth_going = float(prob['prob'])
                        break
            
            return {
                'prediction': int(prediction),
                'confidence': float(prob_worth_going),
                'recommendation': 'GO SURF!' if prediction == 1 else 'Maybe skip this session'
            }
    
    except Exception as e:
        logging.error(f"Prediction error: {e}")
        # Fallback to simple rule-based prediction
        score = 0
        if features['Wind_Quality_Score'] >= 4: score += 2
        if features['Size_Numeric'] >= 4: score += 2
        if features['Pt_Reyes_Wave_Energy'] > 40: score += 1
        
        prediction = 1 if score >= 3 else 0
        return {
            'prediction': prediction,
            'confidence': 0.6,
            'recommendation': 'GO SURF!' if prediction == 1 else 'Maybe skip this session',
            'fallback': True
        }

def surf_predictor(request):
    """
    Cloud Function entry point
    """
    try:
        # Parse request data
        if request.method == 'POST':
            try:
                request_json = request.get_json(silent=True) or {}
            except:
                request_json = {}
        else:
            request_json = {}
        
        # Get current conditions (from request or defaults)
        conditions = get_current_conditions()
        
        # Override with any provided conditions
        if 'conditions' in request_json:
            conditions.update(request_json['conditions'])
        
        # Prepare features for model
        target_time = datetime.now()
        if 'target_datetime' in request_json:
            try:
                target_time = datetime.fromisoformat(request_json['target_datetime'])
            except:
                pass
        
        features = prepare_model_features(conditions, target_time)
        
        # Get prediction
        prediction_result = predict_surf_quality(features)
        
        # Build response
        response = {
            'timestamp': datetime.now().isoformat(),
            'target_datetime': target_time.isoformat(),
            'conditions': conditions,
            'prediction': prediction_result,
            'summary': {
                'should_go': prediction_result['prediction'] == 1,
                'confidence_level': 'High' if prediction_result['confidence'] > 0.7 else 'Medium' if prediction_result['confidence'] > 0.6 else 'Low',
                'recommendation': prediction_result['recommendation']
            }
        }
        
        return json.dumps(response), 200, {'Content-Type': 'application/json'}
        
    except Exception as e:
        logging.error(f"Surf predictor error: {e}")
        error_response = {
            'error': 'Prediction failed',
            'message': str(e),
            'timestamp': datetime.now().isoformat()
        }
        return json.dumps(error_response), 500, {'Content-Type': 'application/json'}