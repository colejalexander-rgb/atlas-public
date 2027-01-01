"""Offline static and simulated execution; no network or Home Assistant calls."""
import json, unittest
from pathlib import Path
from build_sample import ROOT,prefix,rooms,profiles,presets,config
path=ROOT/'packages'/'atlas_sim.yaml'
class SafeSample(unittest.TestCase):
 def setUp(self):
  self.pkg=json.loads(path.read_text())
  self.state={'input_number.'+k:v['initial'] for k,v in self.pkg['input_number'].items()}
  self.state.update({'input_select.'+k:v['initial'] for k,v in self.pkg['input_select'].items()})
 def run_scene(self,scene):
  for step in self.pkg['script'][prefix+scene]['sequence']:
   if 'delay' in step:
    self.assertEqual(set(step),{'delay'}); continue
   entity=step['target']['entity_id']
   self.assertIn(entity,self.state)
   self.assertIn(step['action'],('input_number.set_value','input_select.select_option'))
   self.assertEqual(set(step),{'action','target','data'})
   k=entity.split('.',1)[1]
   if step['action']=='input_number.set_value':
    self.assertTrue(entity.startswith('input_number.'+prefix))
    v=step['data']['value']; cfg=self.pkg['input_number'][k]
    self.assertTrue(cfg['min']<=v<=cfg['max'])
   else:
    self.assertTrue(entity.startswith('input_select.'+prefix))
    v=step['data']['option']; self.assertIn(v,self.pkg['input_select'][k]['options'])
   self.state[entity]=v
 def test_generated_matches(self):
  self.assertEqual(self.pkg,config())
 def test_schema_scope(self):
  self.assertEqual(set(self.pkg),{'input_number','input_select','script'})
  for domain,items in self.pkg.items():
   for key in items:self.assertTrue(key.startswith(prefix))
 def test_scene_states(self):
  for p in presets:
   self.run_scene(p)
   for r in rooms:
    v,c=profiles[p].get(r,(0,'warm'))
    self.assertEqual(self.state['input_number.'+prefix+r+'_brightness'],v)
    self.assertEqual(self.state['input_select.'+prefix+r+'_color'],c)
   self.assertEqual(self.state['input_select.'+prefix+'last_scene'],p)
 def test_goodnight_and_leaving_no_nonlight_targets(self):
  for p in ('goodnight','leaving'):
   self.run_scene('development');self.run_scene(p)
   self.assertTrue(all(self.state['input_number.'+prefix+r+'_brightness']==0 for r in rooms))
 def test_duplicate_scene_idempotent(self):
  for p in presets:
   self.run_scene(p);old=self.state.copy();self.run_scene(p);self.assertEqual(old,self.state)
 def test_manual_override_until_next_scene(self):
  self.run_scene('evening');self.state['input_number.'+prefix+'living_brightness']=10
  self.assertEqual(self.state['input_number.'+prefix+'living_brightness'],10)
  self.run_scene('movie');self.assertEqual(self.state['input_number.'+prefix+'living_brightness'],15)
 def test_no_live_device_actions(self):
  for p in presets:self.run_scene(p)
  self.assertNotIn('switch',self.pkg)
  self.assertNotIn('automation',self.pkg)
 def test_sunrise_preview(self):
  seq=self.pkg['script'][prefix+'morning']['sequence']
  values=[x['data']['value'] for x in seq if x.get('target',{}).get('entity_id')=='input_number.'+prefix+'bedroom_brightness']
  self.assertEqual(values,[5,20,35])
 def test_vacation_no_schedule(self):
  self.assertEqual(self.pkg['script'][prefix+'vacation']['mode'],'single')
  self.assertNotIn('trigger',self.pkg['script'][prefix+'vacation'])
if __name__=='__main__':unittest.main(verbosity=2)
