"""
Configuration settings for CloudWatch Alarm Dashboard
"""

# AWS Configuration
AWS_REGION = 'us-west-2'  # Oregon region

# Environment configurations
ENVIRONMENTS = {
    'DEV': {
        'prefix': 'DEV',
        'region': AWS_REGION,
        'profile': 'default'  # AWS credentials profile name
    },
    'TEST': {
        'prefix': 'TEST',
        'region': AWS_REGION,
        'profile': 'default'
    },
    'STAGING': {
        'prefix': 'STAGING',
        'region': AWS_REGION,
        'profile': 'wfostaging'
    }
    ,
    'PROD-NA1': {
        'prefix': 'PRODUCTION',
        'region': AWS_REGION,
        'profile': 'production'
    }

}


    

# Alarm filtering
ALARM_PREFIX = 'AIRFLOW-TASK'

# Severity color mapping
SEVERITY_COLORS = {
    'CRITICAL': '#FF0000',  # Red
    'MAJOR': '#FF8C00',     # Dark Orange
    'WARNING': '#FFD700',   # Gold
    'MINOR': '#90EE90',     # Light Green
    'INFO': '#87CEEB',      # Sky Blue
    'ERROR': '#FF0000'      # Red (same as critical)
}

# Task types
TASK_TYPES = ['REFINER', 'BATCH_PULLER']

# Severity keywords (including compound severities)
SEVERITY_KEYWORDS = ['CRITICAL', 'MAJOR', 'WARNING', 'MINOR', 'INFO', 'ERROR']

# Refresh interval (seconds)
AUTO_REFRESH_INTERVAL = 60

# Namespace Focal Points - Contact persons for each namespace
NAMESPACE_FOCAL_POINTS = {
    'AAI': ['John Smith', 'Sarah Johnson'],
    'AAN': ['Mike Chen', 'Lisa Wang'],
    'ACD': ['David Brown', 'Emily Davis'],
    'ACM': ['Robert Wilson', 'Jennifer Martinez'],
    'ACS': ['Michael Taylor', 'Jessica Anderson'],
    'ADH': ['Chris Thomas', 'Amanda White'],
    'ADP': ['Daniel Jackson', 'Michelle Harris'],
    'AEB': ['James Martin', 'Laura Thompson'],
    'AFR': ['Kevin Garcia', 'Nicole Robinson'],
    'AIM': ['Brian Clark', 'Rachel Lewis'],
    'AIN': ['Steven Rodriguez', 'Stephanie Lee'],
    'AQM': ['Joseph Walker', 'Kimberly Hall'],
    'ASM': ['Matthew Allen', 'Rebecca Young'],
    'AWM': ['Ryan King', 'Melissa Wright'],
    # Add more namespaces and focal points as needed
    'DEFAULT': ['Operations Team']  # Fallback for unknown namespaces
}
