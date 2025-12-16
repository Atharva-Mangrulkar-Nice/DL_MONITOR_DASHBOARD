from aws_client import CloudWatchClient
from utils import process_alarms_fast

client = CloudWatchClient('us-west-2', 'default')
alarms = client.get_alarms_in_state('ALARM', 'DEV')[:10]
df = process_alarms_fast(alarms)

print(f"Total alarms: {len(df)}")
print(f"\nColumns: {list(df.columns)}\n")
print("Sample alarm types:")
print(df[['Namespace', 'Task Name', 'Alarm Type', 'Severity']].to_string())
