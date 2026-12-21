#!/bin/zsh
set -eu
cd "${0:A:h}"
.venv/bin/python - <<'PY'
import getpass,os,re,tempfile
from pathlib import Path
token=getpass.getpass('请粘贴 Tushare Pro Token 后回车（输入不显示）：').strip()
if not re.fullmatch('[a-zA-Z0-9_-]{24,160}',token):
    raise SystemExit('格式不符，未保存。')
folder=Path.home()/'.config'/'tushare'
folder.mkdir(parents=True,exist_ok=True,mode=0o700)
with tempfile.NamedTemporaryFile('w',dir=folder,delete=False) as f:
    f.write(token)
os.replace(f.name,folder/'token')
print('已保存到 ~/.config/tushare/token，仅当前用户可读。')
PY
