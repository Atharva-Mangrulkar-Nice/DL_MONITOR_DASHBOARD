from aws_client import CloudWatchClient
from utils import process_alarms_fast, add_duration_to_dataframe, generate_focal_point_messages
import config

# Fetch alarms
client = CloudWatchClient('us-west-2', 'default')
alarms = client.get_alarms_in_state('ALARM', 'DEV')[:20]

# Process and add duration
df = process_alarms_fast(alarms, region='us-west-2')
df = add_duration_to_dataframe(df)

print(f"Total alarms: {len(df)}")
print(f"Columns: {list(df.columns)}\n")

# Generate focal point messages
messages = generate_focal_point_messages(df, config.NAMESPACE_FOCAL_POINTS)

print(f"Generated messages for {len(messages)} namespace(s):\n")

for namespace, msg_data in messages.items():
    print(f"Namespace: {namespace}")
    print(f"  Focal Points: {', '.join(msg_data['focal_points'])}")
    print(f"  Critical Alarms: {msg_data['alarm_count']}")
    print(f"  Message Preview (first 300 chars):")
    print(f"  {msg_data['message'][:300]}...")
    print("-" * 80)
