from aws_client import CloudWatchClient
from utils import process_alarms_fast

client = CloudWatchClient('us-west-2', 'default')
alarms = client.get_alarms_in_state('ALARM', 'DEV')[:3]
df = process_alarms_fast(alarms, region='us-west-2')

print(f"Columns: {list(df.columns)}\n")
print("Sample alarm with AWS link:")
print(df[['Alarm Type', 'Severity', 'AWS Link']].to_string())
