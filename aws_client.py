"""
AWS CloudWatch client wrapper for fetching alarm information
"""

import boto3
from typing import List, Dict, Optional
from datetime import datetime
import config


class CloudWatchClient:
    """Wrapper class for AWS CloudWatch operations"""
    
    def __init__(self, region: str = config.AWS_REGION, profile: Optional[str] = None, mfa_token: Optional[str] = None):
        """
        Initialize CloudWatch client
        
        Args:
            region: AWS region
            profile: AWS credentials profile name (optional)
            mfa_token: MFA token code (optional)
        """
        session_kwargs = {'region_name': region}
        if profile:
            session_kwargs['profile_name'] = profile
        
        session = boto3.Session(**session_kwargs)
        
        # If MFA token is provided, assume role with MFA
        if mfa_token:
            try:
                sts = session.client('sts')
                # Get caller identity to determine MFA device ARN
                identity = sts.get_caller_identity()
                account_id = identity['Account']
                user_name = identity['Arn'].split('/')[-1]
                mfa_device_arn = f"arn:aws:iam::{account_id}:mfa/{user_name}"
                
                # Get session token with MFA
                response = sts.get_session_token(
                    SerialNumber=mfa_device_arn,
                    TokenCode=mfa_token
                )
                
                credentials = response['Credentials']
                self.client = boto3.client(
                    'cloudwatch',
                    region_name=region,
                    aws_access_key_id=credentials['AccessKeyId'],
                    aws_secret_access_key=credentials['SecretAccessKey'],
                    aws_session_token=credentials['SessionToken']
                )
            except Exception as e:
                print(f"MFA authentication failed: {e}")
                self.client = session.client('cloudwatch')
        else:
            self.client = session.client('cloudwatch')
            
        self.region = region
    
    def get_all_alarms(self, alarm_name_prefix: Optional[str] = None, state_value: Optional[str] = None) -> List[Dict]:
        """
        Fetch all CloudWatch alarms, optionally filtered by prefix and state
        
        Args:
            alarm_name_prefix: Filter alarms by name prefix
            state_value: Filter by state (ALARM, OK, INSUFFICIENT_DATA)
            
        Returns:
            List of alarm dictionaries
        """
        alarms = []
        kwargs = {'MaxRecords': 100}
        
        if alarm_name_prefix:
            kwargs['AlarmNamePrefix'] = alarm_name_prefix
        
        # OPTIMIZATION: Filter by state at AWS API level
        if state_value:
            kwargs['StateValue'] = state_value
        
        try:
            while True:
                response = self.client.describe_alarms(**kwargs)
                
                # Collect MetricAlarms
                if 'MetricAlarms' in response:
                    alarms.extend(response['MetricAlarms'])
                
                # Check for pagination
                if 'NextToken' in response:
                    kwargs['NextToken'] = response['NextToken']
                else:
                    break
                    
        except Exception as e:
            print(f"Error fetching alarms: {str(e)}")
            return []
        
        return alarms
    
    def get_airflow_task_alarms(self, environment: Optional[str] = None, state_value: Optional[str] = None) -> List[Dict]:
        """
        Fetch all alarms containing 'AIRFLOW-TASK' in the name
        
        Args:
            environment: Filter by environment prefix (e.g., 'DEV', 'TEST', 'PROD')
            state_value: Filter by state (ALARM, OK, INSUFFICIENT_DATA)
            
        Returns:
            List of alarm dictionaries filtered for Airflow tasks
        """
        # OPTIMIZATION: Use AlarmNamePrefix if environment is specified
        # This reduces the number of alarms fetched from AWS
        alarm_prefix = None
        if environment:
            env_config = config.ENVIRONMENTS.get(environment, {})
            env_prefix = env_config.get('prefix', environment)
            alarm_prefix = f"{env_prefix}-{config.ALARM_PREFIX}"
        
        # Fetch alarms with state filter at API level
        all_alarms = self.get_all_alarms(alarm_name_prefix=alarm_prefix, state_value=state_value)
        
        # If we used prefix, we're already filtered, otherwise filter client-side
        if alarm_prefix:
            return all_alarms
        else:
            # Filter for AIRFLOW-TASK alarms
            airflow_alarms = [
                alarm for alarm in all_alarms 
                if config.ALARM_PREFIX in alarm.get('AlarmName', '')
            ]
            
            # Further filter by environment if specified
            if environment:
                airflow_alarms = [
                    alarm for alarm in airflow_alarms
                    if alarm.get('AlarmName', '').startswith(f"{environment}-") or
                       f"-{environment}-" in alarm.get('AlarmName', '') or
                       alarm.get('AlarmName', '').upper().startswith(f"{environment.upper()}-")
                ]
            
            return airflow_alarms
    
    def get_alarms_in_state(self, state: str, environment: Optional[str] = None) -> List[Dict]:
        """
        Get alarms in a specific state (ALARM, OK, INSUFFICIENT_DATA)
        
        Args:
            state: Alarm state to filter by
            environment: Filter by environment prefix
            
        Returns:
            List of alarms in the specified state
        """
        # OPTIMIZATION: Pass state_value to API call
        return self.get_airflow_task_alarms(environment, state_value=state)
    
    def get_alarm_history(self, alarm_name: str, max_records: int = 10) -> List[Dict]:
        """
        Get history of state changes for a specific alarm
        
        Args:
            alarm_name: Name of the alarm
            max_records: Maximum number of history records to fetch
            
        Returns:
            List of history items
        """
        try:
            response = self.client.describe_alarm_history(
                AlarmName=alarm_name,
                HistoryItemType='StateUpdate',
                MaxRecords=max_records
            )
            return response.get('AlarmHistoryItems', [])
        except Exception as e:
            print(f"Error fetching alarm history for {alarm_name}: {str(e)}")
            return []
