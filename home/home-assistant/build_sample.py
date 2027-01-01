"""Generate offline-only Home Assistant helper scripts and matching fixtures."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
prefix='atlas_sim_'
rooms=['bedroom','living','kitchen','hallway','bathroom']
presets=['morning','evening','goodnight','movie','leaving','coming_home','vacation','development','gaming']
profiles={
 'morning':{'bedroom':(35,'warm'),'hallway':(20,'warm')},
 'evening':{'living':(55,'warm'),'kitchen':(60,'warm'),'hallway':(30,'warm')},
 'goodnight':{}, 'movie':{'living':(15,'warm')},
 'leaving':{}, 'coming_home':{'living':(70,'neutral'),'hallway':(50,'neutral')},
 'vacation':{'living':(40,'warm')}, 'development':{'living':(85,'neutral'),'kitchen':(65,'neutral')},
 'gaming':{'living':(25,'warm')}}
def set_num(room, val):
 return {'action':'input_number.set_value','target':{'entity_id':'input_number.'+prefix+room+'_brightness'},'data':{'value':val}}
def set_select(room, val):
 return {'action':'input_select.select_option','target':{'entity_id':'input_select.'+prefix+room+'_color'},'data':{'option':val}}
def config():
 nums={prefix+r+'_brightness':{'name':f'Atlas SIM {r} brightness','min':0,'max':100,'step':1,'mode':'slider','initial':0} for r in rooms}
 selects={prefix+r+'_color':{'name':f'Atlas SIM {r} color','options':['warm','neutral'],'initial':'warm'} for r in rooms}
 selects[prefix+'last_scene']={'name':'Atlas SIM last scene','options':['none']+presets,'initial':'none'}
 scripts={}
 for p, profile in profiles.items():
  seq=[]
  for r in rooms:
   v,c=profile.get(r,(0,'warm'))
   # Sunrise preview has a 3-step ramp, deliberately compressed in demo time.
   if p=='morning' and r=='bedroom':
    seq += [set_num(r,5),{'delay':'00:00:02'},set_num(r,20),{'delay':'00:00:02'}]
   seq += [set_num(r,v),set_select(r,c)]
  seq.append({'action':'input_select.select_option','target':{'entity_id':'input_select.'+prefix+'last_scene'},'data':{'option':p}})
  scripts[prefix+p]={'alias':f'Atlas SIM {p.replace("_"," ")}','mode':'single','sequence':seq}
 return {'input_number':nums,'input_select':selects,'script':scripts}
if __name__=='__main__':
 # JSON is a YAML 1.2 subset; keys quoted to avoid YAML bool coercion.
 (ROOT/'packages'/'atlas_sim.yaml').write_text(json.dumps(config(),indent=2)+'\n')
