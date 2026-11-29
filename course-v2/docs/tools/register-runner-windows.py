"""复用已经授权的 gh 登录注册仓库 runner，令牌仅在进程内及标准输入传递。"""
import json
import subprocess

response=json.loads(subprocess.check_output(['gh','api','--method','POST','repos/ddddddavid66/dhu-mall/actions/runners/registration-token'],text=True))
result=subprocess.run(['wsl.exe','-d','Ubuntu','-u','david','--exec','python3','/mnt/d/David/temp/javaweb/yueji-course/course-v2/docs/tools/register-runner-linux.py'],input=response['token'],text=True,capture_output=True)
if result.returncode:raise RuntimeError('Runner registration failed; inspect its redacted local log')
print('Trusted repository runner configured; credentials were not printed')
