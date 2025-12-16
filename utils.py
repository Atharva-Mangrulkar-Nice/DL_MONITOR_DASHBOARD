"""
Utility functions for parsing and processing CloudWatch alarm data
"""

import re
from typing import Dict, Optional, List
from datetime import datetime, timezone
import pandas as pd


def parse_alarm_name(alarm_name: str) -> Dict[str, Optional[str]]:
    """
    Parse alarm name to extract components
    
    Expected format:
    {ENV}-AIRFLOW-TASK-{NAMESPACE}-{TASK_NAME}-{TASK_TYPE}-{ALARM_TYPE}-{SEVERITY}
    
    Example:
    TEST-AIRFLOW-TASK-DLQATESTING-DLDEBUGSPARK_TEST2-REFINER-TASKEXECUTIONTIME-MAJOR-WARNING
    
    Args:
        alarm_name: Full alarm name string
        
    Returns:
        Dictionary with parsed components
    """
    parts = alarm_name.split('-')
    
    parsed = {
        'env': None,
        'namespace': None,
        'task_name': None,
        'task_type': None,
        'alarm_type': None,
        'severity': None,
        'raw_name': alarm_name
    }
    
    try:
        # Find AIRFLOW-TASK position
        if 'AIRFLOW' in parts and 'TASK' in parts:
            airflow_idx = parts.index('AIRFLOW')
            
            # Environment is before AIRFLOW
            if airflow_idx > 0:
                parsed['env'] = parts[airflow_idx - 1]
            
            # After AIRFLOW-TASK, parse remaining components
            task_idx = parts.index('TASK')
            remaining = parts[task_idx + 1:]
            
            if len(remaining) >= 1:
                parsed['namespace'] = remaining[0]
            
            # Find task type (REFINER or BATCH_PULLER)
            task_type_found = False
            for i, part in enumerate(remaining):
                if part in ['REFINER', 'BATCH_PULLER']:
                    task_type_found = True
                    parsed['task_type'] = part
                    
                    # Task name is everything between namespace and task_type
                    if i > 1:
                        parsed['task_name'] = '-'.join(remaining[1:i])
                    
                    # Alarm type is after task_type
                    if i + 1 < len(remaining):
                        # Find where severity starts (last 1 or 2 parts)
                        # Severity can be single (CRITICAL, MAJOR, WARNING) or compound (CRITICAL-ERROR, MAJOR-WARNING)
                        severity_keywords = ['CRITICAL', 'MAJOR', 'WARNING', 'MINOR', 'INFO', 'ERROR']
                        
                        # Work backwards to find severity
                        for j in range(len(remaining) - 1, i, -1):
                            if remaining[j] in severity_keywords:
                                # Check if there's a compound severity
                                if j > i + 1 and remaining[j-1] in severity_keywords:
                                    parsed['severity'] = f"{remaining[j-1]}-{remaining[j]}"
                                    parsed['alarm_type'] = '-'.join(remaining[i+1:j-1])
                                else:
                                    parsed['severity'] = remaining[j]
                                    parsed['alarm_type'] = '-'.join(remaining[i+1:j])
                                break
                    
                    break
            
            # If task type not found, try alternative parsing
            if not task_type_found and len(remaining) >= 3:
                # Assume: namespace, task_name, alarm_type, severity
                parsed['task_name'] = remaining[1] if len(remaining) > 1 else None
                parsed['alarm_type'] = remaining[2] if len(remaining) > 2 else None
                parsed['severity'] = remaining[-1] if remaining else None
                
    except (ValueError, IndexError) as e:
        print(f"Error parsing alarm name '{alarm_name}': {str(e)}")
    
    return parsed


def calculate_alarm_duration(state_updated_timestamp: datetime) -> Dict[str, int]:
    """
    Calculate how long an alarm has been in its current state
    
    Args:
        state_updated_timestamp: Timestamp when alarm state last changed
        
    Returns:
        Dictionary with duration in days, hours, minutes
    """
    if not state_updated_timestamp:
        return {'days': 0, 'hours': 0, 'minutes': 0, 'total_minutes': 0}
    
    # Ensure timezone awareness
    if state_updated_timestamp.tzinfo is None:
        state_updated_timestamp = state_updated_timestamp.replace(tzinfo=timezone.utc)
    
    now = datetime.now(timezone.utc)
    duration = now - state_updated_timestamp
    
    total_seconds = int(duration.total_seconds())
    total_minutes = total_seconds // 60
    
    days = total_seconds // 86400
    hours = (total_seconds % 86400) // 3600
    minutes = (total_seconds % 3600) // 60
    
    return {
        'days': days,
        'hours': hours,
        'minutes': minutes,
        'total_minutes': total_minutes
    }


def format_duration(duration: Dict[str, int]) -> str:
    """
    Format duration dictionary to human-readable string
    
    Args:
        duration: Duration dictionary from calculate_alarm_duration
        
    Returns:
        Formatted string like "2d 3h 15m"
    """
    parts = []
    if duration['days'] > 0:
        parts.append(f"{duration['days']}d")
    if duration['hours'] > 0:
        parts.append(f"{duration['hours']}h")
    if duration['minutes'] > 0 or not parts:
        parts.append(f"{duration['minutes']}m")
    
    return ' '.join(parts)


def process_alarms_to_dataframe(alarms: List[Dict]) -> pd.DataFrame:
    """
    Convert list of alarm dictionaries to pandas DataFrame with parsed information
    Optimized version - minimal parsing
    
    Args:
        alarms: List of alarm dictionaries from CloudWatch API
        
    Returns:
        DataFrame with processed alarm information
    """
    if not alarms:
        return pd.DataFrame()
    
    # Build lists for each column (faster than dict append)
    alarm_names = []
    severities = []
    namespaces = []
    task_names = []
    alarm_types = []
    durations = []
    duration_minutes = []
    
    for alarm in alarms:
        alarm_name = alarm.get('AlarmName', '')
        alarm_names.append(alarm_name)
        
        # Fast parsing - just split and extract key parts
        parts = alarm_name.split('-')
        
        # Extract severity (last part usually)
        severity = parts[-1] if parts else 'UNKNOWN'
        if len(parts) > 1 and parts[-2] in ['CRITICAL', 'MAJOR', 'MINOR']:
            severity = f"{parts[-2]}-{parts[-1]}"
        severities.append(severity)
        
        # Extract namespace (after TASK)
        namespace = 'UNKNOWN'
        try:
            task_idx = parts.index('TASK')
            if task_idx + 1 < len(parts):
                namespace = parts[task_idx + 1]
        except ValueError:
            pass
        namespaces.append(namespace)
        
        # Extract task name (simple approach - between namespace and known keywords)
        task_name = ''
        if 'TASK' in parts:
            try:
                task_idx = parts.index('TASK')
                remaining = parts[task_idx + 2:]  # Skip namespace
                # Find REFINER or STRUCTURED or first uppercase word
                for i, part in enumerate(remaining):
                    if part in ['REFINER', 'STRUCTURED']:
                        if i > 0:
                            task_name = '-'.join(remaining[:i])
                        break
                if not task_name and len(remaining) > 0:
                    task_name = remaining[0]
            except (ValueError, IndexError):
                pass
        task_names.append(task_name)
        
        # Extract alarm type (simplified)
        alarm_type = ''
        for part in parts:
            if 'TASK' in part and part != 'TASK':
                alarm_type = part
                break
        if not alarm_type and len(parts) > 3:
            alarm_type = parts[-3] if len(parts) > 3 else ''
        alarm_types.append(alarm_type)
        
        # Calculate duration
        state_updated = alarm.get('StateUpdatedTimestamp')
        dur = calculate_alarm_duration(state_updated)
        durations.append(format_duration(dur))
        duration_minutes.append(dur['total_minutes'])
    
    # Create dataframe directly from lists (much faster)
    df = pd.DataFrame({
        'Alarm Name': alarm_names,
        'Severity': severities,
        'Namespace': namespaces,
        'Task Name': task_names,
        'Alarm Type': alarm_types,
        'Duration': durations,
        'Duration Minutes': duration_minutes
    })
    
    # Sort by severity and duration
    severity_order = {'CRITICAL': 0, 'MAJOR': 1, 'WARNING': 2, 'MINOR': 3, 'INFO': 4, 'ERROR': 0}
    df['severity_rank'] = df['Severity'].apply(
        lambda x: severity_order.get(x.split('-')[0] if x and '-' in x else x, 999)
    )
    df = df.sort_values(['severity_rank', 'Duration Minutes'], ascending=[True, False])
    df = df.drop('severity_rank', axis=1)
    
    return df


def process_alarms_fast(alarms: List[Dict], region: str = 'us-west-2') -> pd.DataFrame:
    """
    Super fast processing - no duration calculation
    Only extracts: severity, namespace, task name
    Stores alarm objects for later duration calculation
    """
    if not alarms:
        return pd.DataFrame()
    
    alarm_names = []
    severities = []
    namespaces = []
    task_names = []
    alarm_types = []  # TASKEXECUTIONTIME, TASKFAILURE, etc.
    state_reasons = []
    alarm_objects = []  # Store original alarm data
    
    for alarm in alarms:
        alarm_name = alarm.get('AlarmName', 'UNKNOWN')
        alarm_names.append(alarm_name)
        alarm_objects.append(alarm)  # Store full alarm object
        
        # Fast parsing - just split and extract key parts
        parts = alarm_name.split('-')
        
        # Extract severity (last part usually)
        severity = parts[-1] if parts else 'UNKNOWN'
        if len(parts) > 1 and parts[-2] in ['CRITICAL', 'MAJOR', 'MINOR']:
            severity = f"{parts[-2]}-{parts[-1]}"
        severities.append(severity)
        
        # Extract namespace (after TASK)
        namespace = 'UNKNOWN'
        try:
            task_idx = parts.index('TASK')
            if task_idx + 1 < len(parts):
                namespace = parts[task_idx + 1]
        except ValueError:
            pass
        namespaces.append(namespace)
        
        # Extract task name and alarm type
        task_name = ''
        alarm_type = ''
        if 'TASK' in parts:
            try:
                task_idx = parts.index('TASK')
                remaining = parts[task_idx + 2:]  # Skip namespace
                task_type_idx = -1
                
                # Find task type position (REFINER, STRUCTURED, BATCH_PULLER)
                for i, part in enumerate(remaining):
                    if part in ['REFINER', 'STRUCTURED', 'BATCH_PULLER']:
                        task_type_idx = i
                        if i > 0:
                            task_name = '-'.join(remaining[:i])
                        break
                
                # Extract alarm type (between task_type and severity)
                # Example: ...REFINER-TASKEXECUTIONTIME-CRITICAL-ERROR
                if task_type_idx >= 0 and len(remaining) > task_type_idx + 1:
                    # Find severity keywords to know where alarm type ends
                    severity_keywords = ['CRITICAL', 'MAJOR', 'MINOR', 'WARNING', 'INFO']
                    alarm_type_parts = []
                    for j in range(task_type_idx + 1, len(remaining)):
                        if remaining[j] not in severity_keywords and remaining[j] != 'ERROR':
                            alarm_type_parts.append(remaining[j])
                        else:
                            break
                    if alarm_type_parts:
                        alarm_type = '-'.join(alarm_type_parts)
                
                if not task_name and len(remaining) > 0:
                    task_name = remaining[0]
            except (ValueError, IndexError):
                pass
        task_names.append(task_name)
        alarm_types.append(alarm_type if alarm_type else 'UNKNOWN')
        
        # State reason for context
        state_reasons.append(alarm.get('StateReason', '')[:100])
    
    # Generate AWS console links
    aws_links = []
    for alarm_name in alarm_names:
        # URL encode the alarm name
        from urllib.parse import quote
        encoded_name = quote(alarm_name)
        # AWS CloudWatch console URL format
        link = f"https://{region}.console.aws.amazon.com/cloudwatch/home?region={region}#alarmsV2:alarm/{encoded_name}"
        aws_links.append(link)
    
    # Create dataframe directly from lists
    df = pd.DataFrame({
        'Alarm Name': alarm_names,
        'Severity': severities,
        'Namespace': namespaces,
        'Task Name': task_names,
        'Alarm Type': alarm_types,
        'AWS Link': aws_links,
        'State Reason': state_reasons,
        '_alarm_data': alarm_objects  # Hidden column with full alarm data
    })
    
    # Sort by severity
    severity_order = {'CRITICAL': 0, 'MAJOR': 1, 'WARNING': 2, 'MINOR': 3, 'INFO': 4, 'ERROR': 0}
    df['severity_rank'] = df['Severity'].apply(
        lambda x: severity_order.get(x.split('-')[0] if x and '-' in x else x, 999)
    )
    df = df.sort_values('severity_rank', ascending=True)
    df = df.drop('severity_rank', axis=1)
    
    return df


def add_duration_to_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add duration columns to existing dataframe
    Used when filtering by >1hr button is clicked
    """
    if df.empty or '_alarm_data' not in df.columns:
        return df
    
    durations = []
    duration_minutes = []
    
    for alarm_data in df['_alarm_data']:
        state_updated = alarm_data.get('StateUpdatedTimestamp')
        dur = calculate_alarm_duration(state_updated)
        durations.append(format_duration(dur))
        duration_minutes.append(dur['total_minutes'])
    
    df['Duration'] = durations
    df['Duration Minutes'] = duration_minutes
    
    # Drop the hidden column
    df = df.drop('_alarm_data', axis=1)
    
    return df


def filter_by_duration(df: pd.DataFrame, min_minutes: int = 60) -> pd.DataFrame:
    """
    Filter dataframe by minimum duration
    """
    if df.empty or 'Duration Minutes' not in df.columns:
        return df
    
    return df[df['Duration Minutes'] >= min_minutes]


def get_alarm_statistics(df: pd.DataFrame) -> Dict[str, any]:
    """
    Calculate statistics from alarm DataFrame
    
    Args:
        df: DataFrame with processed alarm information
        
    Returns:
        Dictionary with various statistics
    """
    if df.empty:
        return {
            'total_alarms': 0,
            'by_severity': {},
            'by_namespace': {},
            'critical_over_1hr': 0,
            'major_over_1hr': 0,
            'warning_over_1hr': 0
        }
    
    stats = {
        'total_alarms': len(df),
        'by_severity': df['Severity'].value_counts().to_dict() if 'Severity' in df.columns else {},
        'by_namespace': df['Namespace'].value_counts().to_dict() if 'Namespace' in df.columns else {},
        'critical_over_1hr': len(df[df['Severity'].str.contains('CRITICAL|ERROR', case=False, na=False)]) if 'Severity' in df.columns else 0,
        'major_over_1hr': len(df[df['Severity'].str.contains('MAJOR', na=False)]) if 'Severity' in df.columns else 0,
        'warning_over_1hr': len(df[df['Severity'].str.contains('WARNING', na=False)]) if 'Severity' in df.columns else 0
    }
    
    return stats


def generate_focal_point_messages(df: pd.DataFrame, namespace_focal_points: Dict[str, List[str]]) -> Dict[str, Dict]:
    """
    Generate notification messages for focal points for critical alarms >1hr
    
    Args:
        df: DataFrame with alarm information (must have Duration Minutes column)
        namespace_focal_points: Dictionary mapping namespaces to focal points
        
    Returns:
        Dictionary with namespace as key and message details as value
    """
    if df.empty:
        return {}
    
    # Filter for critical alarms only
    critical_df = df[df['Severity'].str.contains('CRITICAL|ERROR', case=False, na=False)].copy()
    
    # Filter for alarms >1hr if Duration Minutes exists
    if 'Duration Minutes' in critical_df.columns:
        critical_df = critical_df[critical_df['Duration Minutes'] >= 60]
    
    if critical_df.empty:
        return {}
    
    # Group by namespace
    messages = {}
    
    for namespace in critical_df['Namespace'].unique():
        namespace_alarms = critical_df[critical_df['Namespace'] == namespace]
        
        # Get focal points for this namespace
        focal_points = namespace_focal_points.get(namespace, namespace_focal_points.get('DEFAULT', ['Operations Team']))
        
        # Build message
        alarm_details = []
        for _, alarm in namespace_alarms.iterrows():
            detail = {
                'alarm_name': alarm.get('Alarm Name', 'Unknown'),
                'task_name': alarm.get('Task Name', 'Unknown'),
                'alarm_type': alarm.get('Alarm Type', 'Unknown'),
                'severity': alarm.get('Severity', 'Unknown'),
                'duration': alarm.get('Duration', 'Unknown'),
                'aws_link': alarm.get('AWS Link', '#'),
                'state_reason': alarm.get('State Reason', 'No details available')
            }
            alarm_details.append(detail)
        
        # Create message text
        message_text = f"""
🚨 CRITICAL ALARM NOTIFICATION - {namespace}

To: {', '.join(focal_points)}

We have detected {len(alarm_details)} CRITICAL alarm(s) in the {namespace} namespace that have been in ALARM state for more than 1 hour.

ALARM DETAILS:
"""
        
        for i, alarm in enumerate(alarm_details, 1):
            message_text += f"""
{i}. {alarm['task_name']} - {alarm['alarm_type']}
   Severity: {alarm['severity']}
   Duration: {alarm['duration']}
   Reason: {alarm['state_reason']}
   AWS Console: {alarm['aws_link']}
   
"""
        
        message_text += """
REQUIRED ACTION:
Please investigate these alarms immediately and take appropriate action.

---
This is an automated notification from the Airflow Task Alarm Dashboard.
"""
        
        messages[namespace] = {
            'focal_points': focal_points,
            'alarm_count': len(alarm_details),
            'message': message_text,
            'alarms': alarm_details
        }
    
    return messages
