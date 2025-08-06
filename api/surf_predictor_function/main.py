import json
import logging
from datetime import datetime, timedelta
from google.cloud import bigquery
import os

# Initialize BigQuery client
client = bigquery.Client()

def get_default_conditions():
    """
    Get default/fallback surf conditions when no input data is provided
    These should only be used as fallbacks, not as primary data
    """
    return {
        'sf_bar_height': 0,
        'sf_bar_period': 0,
        'sf_bar_direction': 0,
        'wind_category': 'variable',
        'size_category': 'knee',
        'tide_category': 'mid'
    }

def prepare_model_features(conditions, target_datetime=None):
    """
    Prepare features for model prediction
    Handles missing Pt Reyes data gracefully when buoy is offline
    """
    if target_datetime is None:
        target_datetime = datetime.now()
    
    # Check if Pt Reyes data is available
    has_pt_reyes = bool(conditions.get('pt_reyes_height') and 
                       conditions.get('pt_reyes_period'))
    
    if not has_pt_reyes:
        logging.info("Pt Reyes buoy data unavailable - using SF Bar data only")
    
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
        'Pt_Reyes_Height': float(conditions.get('pt_reyes_height', 0) or 0),
        'Pt_Reyes_Period': float(conditions.get('pt_reyes_period', 0) or 0),
        'SF_Bar_Height': float(conditions.get('sf_bar_height', 0) or 0),
        'SF_Bar_Period': float(conditions.get('sf_bar_period', 0) or 0),
        'Pt_Reyes_Wave_Energy': (float(conditions.get('pt_reyes_height', 0) or 0)) * (float(conditions.get('pt_reyes_period', 0) or 0)),
        'SF_Bar_Wave_Energy': (float(conditions.get('sf_bar_height', 0) or 0)) * (float(conditions.get('sf_bar_period', 0) or 0)),
        'Hour_of_Day': target_datetime.hour,
        'Has_Pt_Reyes_Data': 1 if has_pt_reyes else 0,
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
        logging.error(f"BigQuery ML prediction error: {e}")
        logging.info("Using fallback rule-based prediction")
        
        # Fallback to simple rule-based prediction that works without Pt Reyes
        score = 0
        if features['Wind_Quality_Score'] >= 4: score += 2
        if features['Size_Numeric'] >= 4: score += 2
        
        # Only use Pt Reyes energy if data is available
        if features['Has_Pt_Reyes_Data'] and features['Pt_Reyes_Wave_Energy'] > 40:
            score += 1
        # Otherwise, give SF Bar more weight
        elif features['SF_Bar_Wave_Energy'] > 30:
            score += 1
        
        # Adjust confidence based on data availability
        base_confidence = 0.6
        if not features['Has_Pt_Reyes_Data']:
            base_confidence = 0.5  # Lower confidence without Pt Reyes
        
        prediction = 1 if score >= 3 else 0
        return {
            'prediction': prediction,
            'confidence': base_confidence,
            'recommendation': 'GO SURF!' if prediction == 1 else 'Maybe skip this session',
            'fallback': True,
            'partial_data': not features['Has_Pt_Reyes_Data']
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
        
        # Get conditions from request data
        conditions = {}
        
        # Check multiple possible input formats
        if 'conditions' in request_json:
            # Nested format: {"conditions": {"sf_bar_height": 3.1, ...}}
            conditions.update(request_json['conditions'])
        elif request_json:
            # Direct format: {"sf_bar_height": 3.1, "wind_category": "light", ...}
            # Filter out non-condition keys like 'target_datetime'
            condition_keys = {
                'sf_bar_height', 'sf_bar_period', 'sf_bar_direction',
                'pt_reyes_height', 'pt_reyes_period', 'pt_reyes_direction', 
                'wind_category', 'size_category', 'tide_category'
            }
            for key, value in request_json.items():
                if key in condition_keys:
                    conditions[key] = value
        
        # Only use defaults for missing required fields (Pt Reyes fields are optional)
        defaults = get_default_conditions()
        required_fields = ['sf_bar_height', 'sf_bar_period', 'sf_bar_direction', 'wind_category', 'size_category', 'tide_category']
        for key in required_fields:
            if key not in conditions:
                conditions[key] = defaults[key]
        
        # Log data availability
        has_pt_reyes = any(key in conditions for key in ['pt_reyes_height', 'pt_reyes_period', 'pt_reyes_direction'])
        if not has_pt_reyes:
            logging.info("No Pt Reyes buoy data provided - prediction will use SF Bar data only")
        
        # Convert string numbers to floats where needed
        numeric_fields = ['sf_bar_height', 'sf_bar_period', 'sf_bar_direction', 'pt_reyes_height', 'pt_reyes_period', 'pt_reyes_direction']
        for field in numeric_fields:
            if field in conditions and isinstance(conditions[field], str):
                try:
                    conditions[field] = float(conditions[field])
                except (ValueError, TypeError):
                    conditions[field] = 0
        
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
        
        # Log prediction details
        has_pt_reyes = bool(conditions.get('pt_reyes_height'))
        logging.info(f"Prediction made with Pt Reyes data: {has_pt_reyes}, Confidence: {prediction_result['confidence']:.3f}")
        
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
            },
            'data_sources': {
                'pt_reyes_available': has_pt_reyes,
                'sf_bar_available': bool(conditions.get('sf_bar_height')),
                'prediction_mode': 'ml' if not prediction_result.get('fallback') else 'fallback'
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