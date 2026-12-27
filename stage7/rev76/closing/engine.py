"""Binary link between the simulation and the development response model."""
from pathlib import Path
import torch as t,torch.nn as nn,numpy as np,subprocess,threading
t.set_num_threads(1)
exec('class Net'+Path('fit.py').read_text(encoding='utf8').split('class Net')[1].split('class VAE')[0])
net=Net('SVO_Transformer',4)
net.load_state_dict(t.load('weights/0_T04SVO_Transformer_11.pt',map_location='cpu',weights_only=True))
net.eval()
data=np.load('weights/0_scale.npz')
mu=t.Tensor(data['mu']);sd=t.Tensor(data['sd'])
@t.inference_mode()
def forward(buf):
 x=t.from_numpy(np.frombuffer(buf,dtype='<f').copy().reshape(1,20,19))
 return net(((x-mu)/sd).clamp(-6,6)).numpy().astype('<f').tobytes()
for i in range(10):forward(bytes(1520))
def execute(cmd,d,env,out):
 with subprocess.Popen(cmd+['fusion'],cwd=d,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=out) as proc:
  while True:
   buf=proc.stdout.read(1520)
   if not buf:break
   assert len(buf)==1520
   proc.stdin.write(forward(buf));proc.stdin.flush()
  proc.wait()
  return proc
