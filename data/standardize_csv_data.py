#!/usr/bin/env python3
"""
CSV Standardization Script for Surf Data
Standardizes column headers, data formats, and values across all CSV files (2015-2024)
"""

import pandas as pd
import glob
import re
from datetime import datetime
import numpy as np

def standardize_time_format(time_str):
    """Convert various time formats to 24-hour format"""
    if pd.isna(time_str) or time_str == '':
        return None
    
    time_str = str(time_str).strip()
    
    # Handle AM/PM format
    if 'AM' in time_str or 'PM' in time_str:
        try:
            return datetime.strptime(time_str, '%I:%M:%S %p').strftime('%H:%M')
        except:
            try:
                return datetime.strptime(time_str, '%I:%M %p').strftime('%H:%M')
            except:
                return time_str
    
    # Handle 24-hour format
    if ':' in time_str:
        parts = time_str.split(':')
        if len(parts) >= 2:
            try:
                hour = int(parts[0])
                minute = int(parts[1])
                return f"{hour:02d}:{minute:02d}"
            except:
                return time_str
    
    return time_str

def standardize_wind_category(wind_str):
    """Standardize wind descriptions"""
    if pd.isna(wind_str) or wind_str == '':
        return 'unknown'
    
    wind_str = str(wind_str).lower()
    
    if any(word in wind_str for word in ['offshore', 'off']):
        return 'offshore'
    elif any(word in wind_str for word in ['onshore', 'on']):
        return 'onshore'
    elif any(word in wind_str for word in ['glass', 'glassy']):
        return 'glassy'
    elif any(word in wind_str for word in ['light']):
        return 'light'
    elif any(word in wind_str for word in ['side']):
        return 'side'
    elif any(word in wind_str for word in ['variable']):
        return 'variable'
    else:
        return 'other'

def standardize_tide_category(tide_str):
    """Standardize tide descriptions"""
    if pd.isna(tide_str) or tide_str == '':
        return 'unknown'
    
    tide_str = str(tide_str).lower()
    
    # Priority order for compound descriptions
    if 'low' in tide_str and 'ebb' in tide_str:
        return 'low_ebb'
    elif 'low' in tide_str and 'flood' in tide_str:
        return 'low_flood'
    elif 'high' in tide_str and 'ebb' in tide_str:
        return 'high_ebb'
    elif 'high' in tide_str and 'flood' in tide_str:
        return 'high_flood'
    elif 'mid' in tide_str and 'ebb' in tide_str:
        return 'mid_ebb'
    elif 'mid' in tide_str and 'flood' in tide_str:
        return 'mid_flood'
    elif 'low' in tide_str:
        return 'low'
    elif 'high' in tide_str:
        return 'high'
    elif 'mid' in tide_str:
        return 'mid'
    elif 'ebb' in tide_str:
        return 'ebb'
    elif 'flood' in tide_str:
        return 'flood'
    else:
        return 'other'

def extract_buoy_data(buoy_str):
    """Extract wave height and period from buoy string"""
    if pd.isna(buoy_str) or buoy_str == '' or 'offline' in str(buoy_str).lower():
        return None, None, None
    
    buoy_str = str(buoy_str)
    
    # Pattern: height@period direction
    pattern = r'(\d+\.?\d*)@(\d+\.?\d*)\s*(\d+)'
    match = re.search(pattern, buoy_str)
    
    if match:
        height = float(match.group(1))
        period = float(match.group(2))
        direction = int(match.group(3))
        return height, period, direction
    
    return None, None, None

def standardize_size_category(size_str):
    """Standardize wave size descriptions"""
    if pd.isna(size_str) or size_str == '':
        return 'unknown'
    
    size_str = str(size_str).lower()
    
    # Create numeric scale for size
    if 'doh' in size_str:
        return 'double_overhead'
    elif 'ohead' in size_str or 'overhead' in size_str:
        return 'overhead'
    elif any(word in size_str for word in ['hh', 'head']):
        return 'head_high'
    elif 'shoulder' in size_str:
        return 'shoulder'
    elif 'chest' in size_str:
        return 'chest'
    elif 'waist' in size_str:
        return 'waist'
    elif 'knee' in size_str:
        return 'knee'
    else:
        return 'other'

def process_csv_file(file_path):
    """Process individual CSV file"""
    print(f"Processing {file_path}...")
    
    # Handle the 2015 file special case (header split across rows)
    if '2015' in file_path:
        df = pd.read_csv(file_path, skiprows=1)  # Skip the malformed header row
        # Manually set the correct column names
        expected_columns = ['Date', 'Place', 'Score', 'Time', 'Time_Spent', 'Size', 'Wind', 'Pt_Reyes_029', 'Tide']
        if len(df.columns) == len(expected_columns):
            df.columns = expected_columns
            # Add missing SF_Bar_142 column
            df['SF_Bar_142'] = None
    else:
        df = pd.read_csv(file_path)
    
    # Standardize column names
    column_mapping = {
        'Buoy_142': 'SF_Bar_142',
        'SF_Bar_142': 'SF_Bar_142',
        'Time Spent': 'Time_Spent'
    }
    df = df.rename(columns=column_mapping)
    
    # Ensure all required columns exist
    required_columns = ['Date', 'Place', 'Score', 'Time', 'Time_Spent', 'Size', 'Wind', 'Pt_Reyes_029', 'SF_Bar_142', 'Tide']
    for col in required_columns:
        if col not in df.columns:
            df[col] = None
    
    # Standardize data
    df['Time'] = df['Time'].apply(standardize_time_format)
    df['Wind_Category'] = df['Wind'].apply(standardize_wind_category)
    df['Tide_Category'] = df['Tide'].apply(standardize_tide_category)
    df['Size_Category'] = df['Size'].apply(standardize_size_category)
    
    # Extract buoy data
    df[['Pt_Reyes_Height', 'Pt_Reyes_Period', 'Pt_Reyes_Direction']] = df['Pt_Reyes_029'].apply(
        lambda x: pd.Series(extract_buoy_data(x))
    )
    
    df[['SF_Bar_Height', 'SF_Bar_Period', 'SF_Bar_Direction']] = df['SF_Bar_142'].apply(
        lambda x: pd.Series(extract_buoy_data(x))
    )
    
    # Convert date to standard format
    df['Date'] = pd.to_datetime(df['Date'], infer_datetime_format=True)
    
    # Add temporal features
    df['Year'] = df['Date'].dt.year
    df['Month'] = df['Date'].dt.month
    df['Day_of_Week'] = df['Date'].dt.dayofweek
    df['Day_of_Year'] = df['Date'].dt.dayofyear
    
    # Add season
    df['Season'] = df['Month'].apply(lambda x: 
        'Winter' if x in [12, 1, 2] else
        'Spring' if x in [3, 4, 5] else
        'Summer' if x in [6, 7, 8] else
        'Fall'
    )
    
    return df

def main():
    """Main processing function"""
    # Get all CSV files
    csv_files = glob.glob('/home/jtokib/20*.csv')
    csv_files.sort()
    
    all_dataframes = []
    
    for file_path in csv_files:
        try:
            df = process_csv_file(file_path)
            all_dataframes.append(df)
        except Exception as e:
            print(f"Error processing {file_path}: {e}")
    
    # Combine all dataframes
    combined_df = pd.concat(all_dataframes, ignore_index=True)
    
    # Sort by date
    combined_df = combined_df.sort_values('Date')
    
    # Select final columns for export
    final_columns = [
        'Date', 'Year', 'Month', 'Day_of_Week', 'Day_of_Year', 'Season',
        'Place', 'Score', 'Time', 'Time_Spent',
        'Size', 'Size_Category',
        'Wind', 'Wind_Category',
        'Tide', 'Tide_Category',
        'Pt_Reyes_029', 'Pt_Reyes_Height', 'Pt_Reyes_Period', 'Pt_Reyes_Direction',
        'SF_Bar_142', 'SF_Bar_Height', 'SF_Bar_Period', 'SF_Bar_Direction'
    ]
    
    # Ensure all columns exist
    for col in final_columns:
        if col not in combined_df.columns:
            combined_df[col] = None
    
    final_df = combined_df[final_columns]
    
    # Export standardized data
    output_file = '/home/jtokib/surf_sessions_standardized.csv'
    final_df.to_csv(output_file, index=False)
    
    print(f"\nStandardization complete!")
    print(f"Output file: {output_file}")
    print(f"Total records: {len(final_df)}")
    print(f"Date range: {final_df['Date'].min()} to {final_df['Date'].max()}")
    
    # Print summary statistics
    print("\nData Summary:")
    print(f"Wind categories: {final_df['Wind_Category'].value_counts().to_dict()}")
    print(f"Tide categories: {final_df['Tide_Category'].value_counts().to_dict()}")
    print(f"Size categories: {final_df['Size_Category'].value_counts().to_dict()}")
    print(f"Missing buoy data - Pt Reyes: {final_df['Pt_Reyes_Height'].isna().sum()}")
    print(f"Missing buoy data - SF Bar: {final_df['SF_Bar_Height'].isna().sum()}")

if __name__ == "__main__":
    main()