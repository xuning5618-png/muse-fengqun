@echo off
cd /d D:\MUSE\prismos-recovery
set PRISM_EXPOSE_OTP=1
python server.py --port 8787
pause
