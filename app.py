"""
CloudWatch DL Airflow Task Alarm Dashboard
Streamlit application for monitoring CloudWatch alarms
"""

import streamlit as st
import pandas as pd
from datetime import datetime
from aws_client import CloudWatchClient
from utils import get_alarm_statistics
import config


# Page configuration
st.set_page_config(
    page_title="DL Airflow Task Alarm Dashboard",
    page_icon="🚨",
    layout="wide",
    initial_sidebar_state="expanded"
)




@st.cache_data(ttl=30)
def fetch_all_alarms_fast(environment: str, region: str, profile: str, mfa_token: str = None):
    """Fast fetch - get all alarms in ALARM state without processing duration"""
    try:
        client = CloudWatchClient(region=region, profile=profile, mfa_token=mfa_token)
        all_alarms = client.get_alarms_in_state('ALARM', environment=environment)
        
        if not all_alarms:
            return pd.DataFrame(), None
        
        # Process all alarms without duration calculation for speed
        from utils import process_alarms_fast
        df = process_alarms_fast(all_alarms, region=region)
        
        return df, None
    except Exception as e:
        return pd.DataFrame(), str(e)





def main():
    # Header
    st.title("🚨 DL Airflow Task Alarm Dashboard")
    st.markdown("Monitor CloudWatch alarms for Airflow tasks across environments")
    
    # Sidebar for filters
    st.sidebar.header("⚙️ Filters")
    
    # Environment selector
    selected_env = st.sidebar.selectbox(
        "Select Environment",
        options=list(config.ENVIRONMENTS.keys()),
        index=0
    )
    
    env_config = config.ENVIRONMENTS[selected_env]
    
    # MFA Token input (optional)
    st.sidebar.markdown("---")
    with st.sidebar.expander("🔐 MFA Token (Optional)"):
        mfa_token = st.text_input(
            "Enter MFA Token",
            type="password",
            help="Enter your MFA token code if required for this environment",
            key="mfa_token"
        )
    
    st.sidebar.info("⚡ Showing all current ALARM state alarms")
    
    # Display limit
    st.sidebar.markdown("---")
    display_limit = st.sidebar.selectbox(
        "📊 Display Rows",
        options=[25, 50, 100, "All"],
        index=0,
        help="Fewer rows = faster loading"
    )
    
    # Manual refresh button
    if st.sidebar.button("🔄 Refresh Data"):
        st.cache_data.clear()
        st.rerun()
    
    # Fast load all alarms in ALARM state
    with st.spinner(f"⚡ Loading alarms for {selected_env}..."):
        df, error = fetch_all_alarms_fast(
            selected_env,
            env_config['region'],
            env_config.get('profile', 'default'),
            mfa_token=mfa_token if mfa_token else None
        )
    
    if error:
        st.error(f"❌ Error fetching alarms: {error}")
        st.info("💡 Make sure your AWS credentials are configured correctly.")
        return
    
    # Optional: Filter for >1hr button
    st.sidebar.markdown("---")
    st.sidebar.subheader("📊 Duration Analysis")
    
    filter_1hr = st.sidebar.button(
        "⏱️ Show Only >1hr Alarms",
        help="Calculate duration and filter alarms in ALARM state for more than 1 hour"
    )
    
    generate_notifications = st.sidebar.button(
        "📧 Generate Focal Point Notifications",
        help="Generate notification messages for critical alarms >1hr"
    )
    
    # Apply 1hr filter or generate notifications (both need duration calculation)
    if (filter_1hr or generate_notifications) and not df.empty:
        with st.spinner("Calculating durations..."):
            from utils import add_duration_to_dataframe, filter_by_duration
            df = add_duration_to_dataframe(df)
            if filter_1hr:
                df = filter_by_duration(df, min_minutes=60)
    
    stats = get_alarm_statistics(df)
    
    # Display info
    st.sidebar.markdown("---")
    st.sidebar.caption(f"🕒 {datetime.now().strftime('%H:%M:%S')}")
    st.sidebar.caption(f"📍 {env_config['region']}")
    
    # Metrics Row
    filter_text = " (>1hr)" if filter_1hr else ""
    st.subheader(f"📊 {selected_env} - All Alarms in ALARM State{filter_text}")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        critical_total = sum(v for k, v in stats['by_severity'].items() if 'CRITICAL' in str(k) or 'ERROR' in str(k))
        st.metric(
            label="🔴 Critical",
            value=critical_total
        )
    
    with col2:
        major_total = sum(v for k, v in stats['by_severity'].items() if 'MAJOR' in str(k))
        st.metric(
            label="🟠 Major",
            value=major_total
        )
    
    with col3:
        warning_total = sum(v for k, v in stats['by_severity'].items() if 'WARNING' in str(k))
        st.metric(
            label="🟡 Warning",
            value=warning_total
        )
    
    st.markdown("---")
    
    # Focal Point Notifications Section (only show if button clicked)
    if generate_notifications and not df.empty and 'Duration Minutes' in df.columns:
        from utils import generate_focal_point_messages
        focal_messages = generate_focal_point_messages(df, config.NAMESPACE_FOCAL_POINTS)
        
        if focal_messages:
            st.subheader("📧 Focal Point Notifications (Critical Alarms >1hr)")
            
            # Show summary
            total_critical = sum(msg['alarm_count'] for msg in focal_messages.values())
            st.info(f"🔔 {total_critical} critical alarm(s) requiring attention across {len(focal_messages)} namespace(s)")
            
            # Create tabs for each namespace
            namespace_tabs = st.tabs(list(focal_messages.keys()))
            
            for tab, namespace in zip(namespace_tabs, focal_messages.keys()):
                with tab:
                    msg_data = focal_messages[namespace]
                    
                    # Display focal points
                    st.markdown(f"**👥 Focal Points:** {', '.join(msg_data['focal_points'])}")
                    st.markdown(f"**🚨 Critical Alarms:** {msg_data['alarm_count']}")
                    
                    # Display message in text area
                    st.text_area(
                        "Notification Message",
                        value=msg_data['message'],
                        height=400,
                        key=f"msg_{namespace}",
                        help="Copy this message to send to focal points"
                    )
                    
                    # Add copy button
                    if st.button(f"📋 Copy Message", key=f"copy_{namespace}"):
                        st.success("✅ Message copied to clipboard! (Use Ctrl+C to copy from text area)")
                    
                    # Show alarm details in expandable section
                    with st.expander("View Alarm Details"):
                        for i, alarm in enumerate(msg_data['alarms'], 1):
                            st.markdown(f"""
**{i}. {alarm['task_name']}**
- **Alarm Type:** {alarm['alarm_type']}
- **Severity:** {alarm['severity']}
- **Duration:** {alarm['duration']}
- **AWS Link:** [{alarm['alarm_name']}]({alarm['aws_link']})
- **Reason:** {alarm['state_reason']}
                            """)
                            st.markdown("---")
            
            st.markdown("---")
    
    # Filters for table
    if not df.empty:
        filter_col1, filter_col2, filter_col3 = st.columns(3)
        
        with filter_col1:
            # Namespace filter
            namespaces = ['All'] + sorted(df['Namespace'].dropna().unique().tolist())
            selected_namespace = st.selectbox("Filter by Namespace", namespaces)
        
        with filter_col2:
            # Severity filter
            severities = ['All'] + sorted(df['Severity'].dropna().unique().tolist())
            selected_severity = st.selectbox("Filter by Severity", severities)
        
        with filter_col3:
            # Alarm type filter
            alarm_types = ['All'] + sorted(df['Alarm Type'].dropna().unique().tolist())
            selected_alarm_type = st.selectbox("Filter by Alarm Type", alarm_types)
        
        # Apply filters
        filtered_df = df.copy()
        
        if selected_namespace != 'All':
            filtered_df = filtered_df[filtered_df['Namespace'] == selected_namespace]
        
        if selected_severity != 'All':
            filtered_df = filtered_df[filtered_df['Severity'] == selected_severity]
        
        if selected_alarm_type != 'All':
            filtered_df = filtered_df[filtered_df['Alarm Type'] == selected_alarm_type]
        
        st.subheader(f"📋 Alarms ({len(filtered_df)} total)")
        
        # Display table with pagination
        if not filtered_df.empty:
            # Select columns to display
            # Include Duration only if available (when >1hr filter clicked)
            # Exclude hidden columns
            available_columns = [col for col in filtered_df.columns.tolist() if not col.startswith('_')]
            display_columns = ['Severity', 'Namespace', 'Task Name', 'Alarm Type']
            if 'Duration' in available_columns:
                display_columns.insert(1, 'Duration')
            if 'AWS Link' in available_columns:
                display_columns.append('AWS Link')
            
            display_df = filtered_df[[col for col in display_columns if col in filtered_df.columns]].copy()
            
            # Apply display limit
            total_rows = len(display_df)
            if display_limit != "All":
                # Add pagination
                rows_per_page = display_limit
                total_pages = (total_rows + rows_per_page - 1) // rows_per_page
                
                if total_pages > 1:
                    col_page1, col_page2, col_page3 = st.columns([1, 2, 1])
                    with col_page2:
                        page = st.selectbox(
                            "Page",
                            options=range(1, total_pages + 1),
                            format_func=lambda x: f"Page {x} of {total_pages}"
                        )
                    
                    start_idx = (page - 1) * rows_per_page
                    end_idx = min(start_idx + rows_per_page, total_rows)
                    display_df = display_df.iloc[start_idx:end_idx]
                    
                    st.caption(f"Showing {start_idx + 1}-{end_idx} of {total_rows} alarms")
                else:
                    display_df = display_df.head(rows_per_page)
                    st.caption(f"Showing all {total_rows} alarms")
            else:
                st.caption(f"Showing all {total_rows} alarms")
            
            # Display without styling for faster rendering
            # Color indicator in Severity column
            display_df['Severity'] = display_df['Severity'].apply(
                lambda x: f"🔴 {x}" if x and ('CRITICAL' in x or 'ERROR' in x) else
                         f"🟠 {x}" if x and 'MAJOR' in x else
                         f"🟡 {x}" if x and 'WARNING' in x else str(x)
            )
            
            st.dataframe(
                display_df,
                use_container_width=True,
                height=600,
                hide_index=True,
                column_config={
                    "AWS Link": st.column_config.LinkColumn(
                        "AWS Console",
                        help="Click to open alarm in AWS CloudWatch console"
                    )
                } if 'AWS Link' in display_df.columns else None
            )
            
            # Download button - download all filtered data (not just displayed page)
            download_df = filtered_df[display_columns].copy()
            csv = download_df.to_csv(index=False)
            st.download_button(
                label=f"📥 Download All {len(filtered_df)} Alarms as CSV",
                data=csv,
                file_name=f"alarms_{selected_env}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv"
            )
        else:
            st.info("No alarms match the selected filters.")
    else:
        filter_msg = " >1hr" if filter_1hr else ""
        st.success(f"✅ No alarms{filter_msg} in ALARM state!")
    



if __name__ == "__main__":
    main()
