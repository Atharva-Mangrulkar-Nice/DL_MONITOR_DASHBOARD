"""
Performance Diagnostic Script
Shows exactly which AWS API calls are made and how long each step takes
"""

import time
import boto3
from aws_client import CloudWatchClient
import config

def diagnose_performance(environment='DEV'):
    print("=" * 80)
    print("AWS CloudWatch API Performance Diagnosis")
    print("=" * 80)
    print()
    
    # Step 1: Create client
    print("STEP 1: Creating CloudWatch client")
    start = time.time()
    env_config = config.ENVIRONMENTS[environment]
    client = CloudWatchClient(
        region=env_config['region'],
        profile=env_config.get('profile', 'default')
    )
    elapsed = time.time() - start
    print(f"✓ Client created in {elapsed:.2f} seconds")
    print()
    
    # Step 2: Fetch ALL alarms (this is the bottleneck!)
    print("STEP 2: Fetching ALL CloudWatch alarms from AWS")
    print("=" * 80)
    print("API CALL: client.describe_alarms(MaxRecords=100)")
    print("This fetches ALL alarms in the region, not just AIRFLOW-TASK alarms")
    print("AWS does NOT support server-side filtering by substring in alarm name")
    print("=" * 80)
    start = time.time()
    
    all_alarms = []
    kwargs = {'MaxRecords': 100}
    page_count = 0
    
    try:
        while True:
            page_count += 1
            page_start = time.time()
            response = client.client.describe_alarms(**kwargs)
            page_elapsed = time.time() - page_start
            
            if 'MetricAlarms' in response:
                alarms_in_page = len(response['MetricAlarms'])
                all_alarms.extend(response['MetricAlarms'])
                print(f"  Page {page_count}: {alarms_in_page} alarms fetched in {page_elapsed:.2f}s")
            
            if 'NextToken' in response:
                kwargs['NextToken'] = response['NextToken']
            else:
                break
    except Exception as e:
        print(f"Error: {e}")
    
    elapsed = time.time() - start
    print()
    print(f"✓ Fetched {len(all_alarms)} total alarms in {elapsed:.2f} seconds ({page_count} API calls)")
    print()
    
    # Step 3: Filter for AIRFLOW-TASK alarms (client-side)
    print("STEP 3: Filtering for AIRFLOW-TASK alarms (client-side)")
    start = time.time()
    airflow_alarms = [
        alarm for alarm in all_alarms
        if 'AIRFLOW-TASK' in alarm.get('AlarmName', '')
    ]
    elapsed = time.time() - start
    print(f"✓ Filtered to {len(airflow_alarms)} AIRFLOW-TASK alarms in {elapsed:.2f} seconds")
    print()
    
    # Step 4: Filter by environment (client-side)
    print(f"STEP 4: Filtering for {environment} environment (client-side)")
    start = time.time()
    env_prefix = config.ENVIRONMENTS[environment]['prefix']
    env_alarms = [
        alarm for alarm in airflow_alarms
        if alarm.get('AlarmName', '').startswith(f"{env_prefix}-")
    ]
    elapsed = time.time() - start
    print(f"✓ Filtered to {len(env_alarms)} {environment} alarms in {elapsed:.2f} seconds")
    print()
    
    # Step 5: Filter by state (client-side)
    print("STEP 5: Filtering for ALARM state (client-side)")
    start = time.time()
    alarm_state_alarms = [
        alarm for alarm in env_alarms
        if alarm.get('StateValue', '') == 'ALARM'
    ]
    elapsed = time.time() - start
    print(f"✓ Filtered to {len(alarm_state_alarms)} alarms in ALARM state in {elapsed:.2f} seconds")
    print()
    
    # Step 6: Parse and create DataFrame
    print("STEP 6: Parsing alarm names and creating DataFrame")
    start = time.time()
    from utils import process_alarms_fast
    df = process_alarms_fast(alarm_state_alarms)
    elapsed = time.time() - start
    print(f"✓ Processed {len(df)} alarms in {elapsed:.2f} seconds")
    print()
    
    # Summary
    print("=" * 80)
    print("PERFORMANCE BOTTLENECK ANALYSIS")
    print("=" * 80)
    print()
    print("🔴 THE PROBLEM:")
    print("   AWS CloudWatch describe_alarms() API does NOT support filtering by")
    print("   substring in alarm names. We must fetch ALL alarms in the region,")
    print("   then filter client-side.")
    print()
    print(f"📊 NUMBERS:")
    print(f"   Total alarms in region: {len(all_alarms)}")
    print(f"   AIRFLOW-TASK alarms: {len(airflow_alarms)} ({len(airflow_alarms)/len(all_alarms)*100:.1f}%)")
    print(f"   {environment} alarms: {len(env_alarms)} ({len(env_alarms)/len(all_alarms)*100:.1f}%)")
    print(f"   In ALARM state: {len(alarm_state_alarms)} ({len(alarm_state_alarms)/len(all_alarms)*100:.1f}%)")
    print()
    print("💡 SOLUTIONS:")
    print("   1. Use AlarmNamePrefix if all your alarms start with same prefix")
    print("      Example: describe_alarms(AlarmNamePrefix='DEV-AIRFLOW-TASK')")
    print()
    print("   2. Use StateValue filter in API call (we're already doing this)")
    print("      Example: describe_alarms(StateValue='ALARM')")
    print()
    print("   3. Cache results longer (currently 30 seconds)")
    print()
    print("   4. Create separate alarms for each environment in different regions")
    print("      or use tags to filter")
    print()
    print("=" * 80)

if __name__ == "__main__":
    diagnose_performance('DEV')
