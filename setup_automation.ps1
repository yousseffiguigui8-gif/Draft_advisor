# Script to automate the daily running of the League of Legends AI Draft Advisor ETL Pipeline
# This will create a Windows Scheduled Task to run etl_pipeline.py every day at 3:00 AM.

$Action = New-ScheduledTaskAction -Execute "python" -Argument "C:\Users\youss\OneDrive\Desktop\lol\etl_pipeline.py" -WorkingDirectory "C:\Users\youss\OneDrive\Desktop\lol"
$Trigger = New-ScheduledTaskTrigger -Daily -At 3am
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -Hidden

Register-ScheduledTask -Action $Action -Trigger $Trigger -Settings $Settings -TaskName "LeagueAIDraftAdvisor_ETL" -Description "Daily automated stats pull for the League of Legends Draft Advisor AI."

Write-Host "Automation setup complete! The ETL pipeline will now run automatically in the background every day at 3:00 AM."
Write-Host "Stored in Windows Task Scheduler as 'LeagueAIDraftAdvisor_ETL'."
