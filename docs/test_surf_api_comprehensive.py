#!/usr/bin/env python3
"""
Comprehensive API Testing Script
Tests the surf prediction API with a wide range of conditions to validate 
that we get varied predictions, not just binary good/bad results.
"""

import requests
import json
import time
from itertools import product

API_URL = "https://us-central1-jtokib.cloudfunctions.net/surf-predictor"

# Define test condition ranges
wind_categories = ["offshore", "onshore", "glassy", "light", "side", "variable"]
size_categories = ["knee", "waist", "chest", "shoulder", "head_high", "overhead", "double_overhead"]  
tide_categories = ["low", "mid", "high", "low_ebb", "mid_ebb", "high_ebb", "low_flood", "mid_flood", "high_flood"]

# Buoy data ranges (realistic values)
buoy_heights = [1.0, 2.5, 4.0, 6.0, 8.0, 12.0]
buoy_periods = [8, 10, 12, 14, 16, 18]

def test_api_call(conditions):
    """Make API call and return results"""
    try:
        payload = {"conditions": conditions}
        response = requests.post(API_URL, json=payload, timeout=30)
        
        if response.status_code == 200:
            data = response.json()
            return {
                'success': True,
                'prediction': data['prediction']['prediction'],
                'confidence': data['prediction']['confidence'],
                'recommendation': data['prediction']['recommendation'],
                'should_go': data['summary']['should_go'],
                'confidence_level': data['summary']['confidence_level'],
                'fallback': data['prediction'].get('fallback', False)
            }
        else:
            return {'success': False, 'error': f"HTTP {response.status_code}"}
    
    except Exception as e:
        return {'success': False, 'error': str(e)}

def run_comprehensive_tests():
    """Run comprehensive test suite"""
    print("🏄‍♂️ COMPREHENSIVE SURF API TESTING")
    print("=" * 50)
    
    results = []
    
    # Test 1: Basic categorical combinations (sample to avoid too many requests)
    print("\n📊 Test 1: Basic Categorical Combinations")
    basic_tests = [
        # Perfect conditions
        {"wind_category": "offshore", "size_category": "overhead", "tide_category": "mid_ebb"},
        {"wind_category": "glassy", "size_category": "head_high", "tide_category": "low"},
        
        # Good conditions  
        {"wind_category": "offshore", "size_category": "shoulder", "tide_category": "high"},
        {"wind_category": "light", "size_category": "head_high", "tide_category": "mid_flood"},
        
        # Mixed conditions
        {"wind_category": "offshore", "size_category": "waist", "tide_category": "mid"},
        {"wind_category": "side", "size_category": "head_high", "tide_category": "low_ebb"},
        {"wind_category": "glassy", "size_category": "chest", "tide_category": "high_flood"},
        
        # Marginal conditions
        {"wind_category": "light", "size_category": "shoulder", "tide_category": "mid"},
        {"wind_category": "variable", "size_category": "waist", "tide_category": "high"},
        
        # Poor conditions
        {"wind_category": "onshore", "size_category": "knee", "tide_category": "low"},
        {"wind_category": "onshore", "size_category": "waist", "tide_category": "high"},
        
        # Terrible conditions
        {"wind_category": "onshore", "size_category": "knee", "tide_category": "mid"},
    ]
    
    for i, conditions in enumerate(basic_tests):
        print(f"Testing {i+1:2d}: {conditions}")
        result = test_api_call(conditions)
        
        if result['success']:
            results.append({**conditions, **result})
            prediction_emoji = "🟢" if result['should_go'] else "🔴"
            print(f"         → {prediction_emoji} {result['recommendation']} (confidence: {result['confidence']:.2f}, {result['confidence_level']})")
            if result['fallback']:
                print(f"         → ⚠️  Using fallback prediction")
        else:
            print(f"         → ❌ ERROR: {result['error']}")
        
        time.sleep(0.5)  # Rate limiting
    
    # Test 2: Buoy data variations
    print(f"\n📊 Test 2: Buoy Data Variations")
    buoy_tests = [
        # Small waves, different periods
        {"wind_category": "offshore", "size_category": "shoulder", "tide_category": "mid_ebb", "pt_reyes_height": 2.0, "pt_reyes_period": 8},
        {"wind_category": "offshore", "size_category": "shoulder", "tide_category": "mid_ebb", "pt_reyes_height": 2.0, "pt_reyes_period": 14},
        
        # Medium waves, different periods  
        {"wind_category": "offshore", "size_category": "head_high", "tide_category": "mid_ebb", "pt_reyes_height": 4.0, "pt_reyes_period": 10},
        {"wind_category": "offshore", "size_category": "head_high", "tide_category": "mid_ebb", "pt_reyes_height": 4.0, "pt_reyes_period": 16},
        
        # Large waves, different conditions
        {"wind_category": "glassy", "size_category": "overhead", "tide_category": "low", "pt_reyes_height": 8.0, "pt_reyes_period": 12},
        {"wind_category": "onshore", "size_category": "overhead", "tide_category": "low", "pt_reyes_height": 8.0, "pt_reyes_period": 12},
        
        # Both buoys with data
        {"wind_category": "offshore", "size_category": "head_high", "tide_category": "mid_ebb", 
         "pt_reyes_height": 4.0, "pt_reyes_period": 12, "sf_bar_height": 3.5, "sf_bar_period": 11},
    ]
    
    for i, conditions in enumerate(buoy_tests):
        print(f"Testing {i+1:2d}: Wind={conditions['wind_category']}, Size={conditions['size_category']}, PR Height={conditions.get('pt_reyes_height', 'N/A')}")
        result = test_api_call(conditions)
        
        if result['success']:
            results.append({**conditions, **result})
            prediction_emoji = "🟢" if result['should_go'] else "🔴"
            print(f"         → {prediction_emoji} {result['recommendation']} (confidence: {result['confidence']:.2f})")
        else:
            print(f"         → ❌ ERROR: {result['error']}")
        
        time.sleep(0.5)
    
    # Test 3: Edge cases
    print(f"\n📊 Test 3: Edge Cases")
    edge_tests = [
        # Missing buoy data
        {"wind_category": "offshore", "size_category": "head_high", "tide_category": "mid_ebb"},
        
        # Extreme conditions
        {"wind_category": "offshore", "size_category": "double_overhead", "tide_category": "low_ebb", "pt_reyes_height": 15.0, "pt_reyes_period": 20},
        {"wind_category": "onshore", "size_category": "double_overhead", "tide_category": "high_flood", "pt_reyes_height": 15.0, "pt_reyes_period": 8},
        
        # Contradictory conditions (small waves, long period)
        {"wind_category": "glassy", "size_category": "waist", "tide_category": "mid", "pt_reyes_height": 1.5, "pt_reyes_period": 18},
        
        # Contradictory conditions (big waves, short period)  
        {"wind_category": "offshore", "size_category": "overhead", "tide_category": "low", "pt_reyes_height": 8.0, "pt_reyes_period": 6},
    ]
    
    for i, conditions in enumerate(edge_tests):
        print(f"Testing {i+1:2d}: {conditions}")
        result = test_api_call(conditions)
        
        if result['success']:
            results.append({**conditions, **result})
            prediction_emoji = "🟢" if result['should_go'] else "🔴"
            print(f"         → {prediction_emoji} {result['recommendation']} (confidence: {result['confidence']:.2f})")
        else:
            print(f"         → ❌ ERROR: {result['error']}")
        
        time.sleep(0.5)
    
    return results

def analyze_results(results):
    """Analyze test results for variety and patterns"""
    print(f"\n📈 RESULTS ANALYSIS")
    print("=" * 50)
    
    if not results:
        print("❌ No successful results to analyze!")
        return
    
    # Basic stats
    total_tests = len(results)
    go_surf_count = sum(1 for r in results if r['should_go'])
    skip_count = total_tests - go_surf_count
    
    print(f"Total successful tests: {total_tests}")
    print(f"'GO SURF!' predictions: {go_surf_count} ({go_surf_count/total_tests*100:.1f}%)")
    print(f"'Skip' predictions: {skip_count} ({skip_count/total_tests*100:.1f}%)")
    
    # Confidence distribution
    confidences = [r['confidence'] for r in results]
    high_conf = sum(1 for c in confidences if c > 0.7)
    med_conf = sum(1 for c in confidences if 0.6 < c <= 0.7)
    low_conf = sum(1 for c in confidences if c <= 0.6)
    
    print(f"\nConfidence Distribution:")
    print(f"High confidence (>70%): {high_conf} ({high_conf/total_tests*100:.1f}%)")
    print(f"Medium confidence (60-70%): {med_conf} ({med_conf/total_tests*100:.1f}%)")
    print(f"Low confidence (≤60%): {low_conf} ({low_conf/total_tests*100:.1f}%)")
    
    # Fallback usage
    fallback_count = sum(1 for r in results if r.get('fallback', False))
    print(f"Fallback predictions used: {fallback_count} ({fallback_count/total_tests*100:.1f}%)")
    
    # Confidence range
    min_conf = min(confidences)
    max_conf = max(confidences)
    avg_conf = sum(confidences) / len(confidences)
    
    print(f"\nConfidence Range:")
    print(f"Minimum: {min_conf:.3f}")
    print(f"Maximum: {max_conf:.3f}")
    print(f"Average: {avg_conf:.3f}")
    
    # Check for variety (this was the main concern)
    unique_confidences = len(set(round(c, 2) for c in confidences))
    print(f"\nPrediction Variety:")
    print(f"Unique confidence values: {unique_confidences} (out of {total_tests} tests)")
    
    if unique_confidences < 3:
        print("⚠️  WARNING: Low prediction variety detected!")
    elif go_surf_count == 0 or skip_count == 0:
        print("⚠️  WARNING: Only getting one type of prediction!")
    else:
        print("✅ Good prediction variety detected!")
    
    # Show most confident GO and SKIP predictions
    go_predictions = [r for r in results if r['should_go']]
    skip_predictions = [r for r in results if not r['should_go']]
    
    if go_predictions:
        best_go = max(go_predictions, key=lambda x: x['confidence'])
        print(f"\nMost confident 'GO SURF!': {best_go['confidence']:.3f}")
        print(f"  Conditions: wind={best_go['wind_category']}, size={best_go['size_category']}, tide={best_go['tide_category']}")
    
    if skip_predictions:
        best_skip = max(skip_predictions, key=lambda x: x['confidence'])
        print(f"\nMost confident 'Skip': {best_skip['confidence']:.3f}")
        print(f"  Conditions: wind={best_skip['wind_category']}, size={best_skip['size_category']}, tide={best_skip['tide_category']}")
    
    return {
        'total_tests': total_tests,
        'go_surf_percent': go_surf_count/total_tests*100,
        'unique_confidences': unique_confidences,
        'avg_confidence': avg_conf,
        'fallback_percent': fallback_count/total_tests*100,
        'variety_good': unique_confidences >= 3 and go_surf_count > 0 and skip_count > 0
    }

if __name__ == "__main__":
    print("Starting comprehensive surf API testing...")
    
    # Run tests
    results = run_comprehensive_tests()
    
    # Analyze results
    analysis = analyze_results(results)
    
    # Final verdict
    print(f"\n🎯 FINAL VERDICT")
    print("=" * 50)
    
    if analysis and analysis['variety_good']:
        print("✅ API PASSED: Good prediction variety detected!")
        print("✅ Model is working correctly with varied outputs")
    else:
        print("❌ API ISSUE: Limited prediction variety detected!")
        print("❌ Model may need debugging")
    
    print(f"\nTest completed at {time.strftime('%Y-%m-%d %H:%M:%S')}")