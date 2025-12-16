# CloudWatch DL Airflow Task Alarm Dashboard

A Streamlit-based dashboard for monitoring AWS CloudWatch alarms for Airflow tasks across multiple environments.

## Features

- 📊 **Real-time Monitoring**: View active alarms across DEV, TEST, and PROD environments
- 🎨 **Color-Coded Severity**: Visual indicators for CRITICAL (red), MAJOR (orange), and WARNING (yellow) alarms
- ⏰ **Duration Tracking**: See how long each alarm has been active
- 🔍 **Advanced Filtering**: Filter by namespace, task type, and severity
- 📈 **Statistics**: View alarm counts and trends by severity
- 🔄 **Auto-Refresh**: Optional 60-second auto-refresh capability
- 📥 **Export**: Download alarm data as CSV

## Installation

1. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```

2. **Configure AWS Credentials**:
   Make sure your AWS credentials are configured. You can use:
   ```powershell
   aws configure
   ```
   Or set environment variables:
   ```powershell
   $env:AWS_ACCESS_KEY_ID="your-access-key"
   $env:AWS_SECRET_ACCESS_KEY="your-secret-key"
   $env:AWS_DEFAULT_REGION="us-east-1"
   ```

3. **Update Configuration**:
   Edit `config.py` to set your AWS region and environment settings:
   ```python
   AWS_REGION = 'us-east-1'  # Change to your region
   ```

## Usage

Run the dashboard:
```powershell
streamlit run app.py
```

The dashboard will open in your default web browser at `http://localhost:8501`

## Alarm Naming Convention

The dashboard parses alarms with the following naming convention:

```
{ENV}-AIRFLOW-TASK-{NAMESPACE}-{TASK_NAME}-{TASK_TYPE}-{ALARM_TYPE}-{SEVERITY}
```

**Example**:
```
TEST-AIRFLOW-TASK-DLQATESTING-DLDEBUGSPARK_TEST2-REFINER-TASKEXECUTIONTIME-MAJOR-WARNING
```

**Components**:
- `TEST` - Environment (DEV, TEST, PROD)
- `AIRFLOW-TASK` - Common identifier for Airflow task alarms
- `DLQATESTING` - Namespace for the task
- `DLDEBUGSPARK_TEST2` - Task name
- `REFINER` - Task type (REFINER or BATCH_PULLER)
- `TASKEXECUTIONTIME` - Alarm type
- `MAJOR-WARNING` - Severity level

## Project Structure

```
DL_MONITOR_DASHBOARD/
├── app.py              # Main Streamlit dashboard application
├── aws_client.py       # AWS CloudWatch client wrapper
├── utils.py            # Alarm parsing and processing utilities
├── config.py           # Configuration settings
├── requirements.txt    # Python dependencies
└── README.md          # This file
```

## Configuration

### Environment Settings (`config.py`)

```python
ENVIRONMENTS = {
    'DEV': {
        'prefix': 'DEV',
        'region': AWS_REGION,
        'profile': 'default'
    },
    'TEST': {...},
    'PROD': {...}
}
```

### Severity Colors

- 🔴 **CRITICAL**: Red (`#FF0000`)
- 🟠 **MAJOR**: Dark Orange (`#FF8C00`)
- 🟡 **WARNING**: Gold (`#FFD700`)
- 🟢 **MINOR**: Light Green (`#90EE90`)
- 🔵 **INFO**: Sky Blue (`#87CEEB`)

## Dashboard Features

### Metrics Overview
- Total active alarms
- Breakdown by severity (Critical, Major, Warning)
- Alarms active for more than 1 hour

### Filtering Options
- Environment selector (DEV, TEST, PROD)
- Namespace filter
- Task type filter (REFINER, BATCH_PULLER)
- Severity filter

### Data Table
Displays detailed information for each alarm:
- Alarm Name
- State
- Severity
- Duration (how long in alarm state)
- Namespace
- Task Name
- Task Type
- Alarm Type
- State Reason

## Troubleshooting

### AWS Credentials Error
If you see an AWS credentials error:
1. Verify credentials: `aws sts get-caller-identity`
2. Check region configuration in `config.py`
3. Ensure IAM permissions include `cloudwatch:DescribeAlarms`

### No Alarms Displayed
- Verify alarm naming follows the expected convention
- Check that alarms contain "AIRFLOW-TASK" in their names
- Ensure you're checking the correct AWS region
- Verify alarms exist in ALARM state (not OK or INSUFFICIENT_DATA)

## Future Enhancements

- [ ] Multi-environment view on single dashboard
- [ ] Historical alarm trend analysis
- [ ] Alert notifications (email/Slack)
- [ ] Alarm acknowledgment system
- [ ] Custom alarm name pattern support
- [ ] Integration with Airflow DAG metadata

## License

Internal use only
