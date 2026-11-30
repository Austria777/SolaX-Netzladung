"""Execute the delivered YAML decisions against a small HA service/state simulator.

This does not implement Home Assistant's scheduler, Modbus, firmware or hardware.
"""
from pathlib import Path
import json
import sys
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace
import unittest
import yaml
from jinja2.nativetypes import NativeEnvironment

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = yaml.safe_load((ROOT/'packages/solax_netzladung.yaml').read_text())
GUARDED = yaml.safe_load((ROOT/'examples/no_discharge_ersetzen.yaml').read_text())

class Halt(Exception): pass

class States:
    def __init__(self, sim, prefix=''): self.sim, self.prefix = sim, prefix
    def __call__(self, id): return self.sim.values.get(id, 'unknown')
    def __getattr__(self, key):
        id = self.prefix+key
        if not self.prefix: return States(self.sim, key+'.')
        if id not in self.sim.values: raise AttributeError(id)
        return SimpleNamespace(state=self.sim.values[id], last_reported=self.sim.reports.get(id,self.sim.clock))

class Simulation:
    def __init__(self):
        self.clock = datetime(2026,11,30,6,tzinfo=timezone.utc)
        self.values = {
            'sensor.solax_m_battery_capacity_2':'7',
            'sensor.solax_m_measured_power':'-1000',
            'sensor.marstek_venus_modbus_ac_leistung':'0',
            'number.marstek_venus_modbus_ladeleistung_einstellen':'0',
            'number.marstek_venus_modbus_entladeleistung_einstellen':'0',
            'number.solax_m_remotecontrol_active_power':'0',
            'number.solax_m_remotecontrol_duration':'20',
            'number.solax_m_remotecontrol_autorepeat_duration':'10200',
            'number.solax_m_remotecontrol_import_limit':'16500',
            'select.solax_m_remotecontrol_power_control':'Disabled',
            'select.solax_m_remotecontrol_set_type':'Set',
            'select.solax_m_remotecontrol_power_control_mode':'Disabled',
            'select.solax_m_charger_use_mode':'Self Use Mode',
            'switch.marstek_pv_manager_regelung_aktiv':'on',
            'switch.marstek_pv_manager_mindest_soc_nachtladung':'on',
            'switch.marstek_pv_manager_notfall_netzladung':'off',
            'input_boolean.marstek_10_soc_nachtladung':'off',
            'input_boolean.solax_netzladung_aktiv':'off',
            'input_boolean.solax_netzladung_freigabe':'on',
            'input_boolean.solax_netzladung_fehler':'off',
            'input_text.solax_netzladung_sicherung':'{}',
            'input_datetime.solax_netzladung_beginn':'05:00:00',
            'input_datetime.solax_netzladung_ende':'07:00:00',
            'input_number.solax_netzladung_start_soc':'8',
            'input_number.solax_netzladung_ziel_soc':'10',
            'input_number.solax_netzladung_leistung':'3000',
            'input_number.solax_netzladung_netzlimit':'5000',
        }
        self.reports = {}
        self.calls=[]
        self.delay_hook = None
        self.env=NativeEnvironment()
        def from_json(s, default=None):
            try: return json.loads(s)
            except (ValueError,TypeError): return default
        self.env.filters.update(from_json=from_json,to_json=json.dumps)
    def render(self, v, ctx):
        if isinstance(v,str) and ('{{' in v or '{%' in v):
            return self.env.from_string(v).render(**ctx)
        if isinstance(v,dict): return {k:self.render(x,ctx) for k,x in v.items()}
        if isinstance(v,list): return [self.render(x,ctx) for x in v]
        return v
    def context(self):
        def is_number(x):
            try:
                from math import isfinite
                return isfinite(float(x))
            except (ValueError,TypeError): return False
        def timestamp(x, default=0):
            try: return x.timestamp() if hasattr(x,'timestamp') else datetime.fromisoformat(x).timestamp()
            except (ValueError,TypeError): return default
        return dict(states=States(self),is_state=lambda e,v:self.values.get(e)==v,
                    is_number=is_number, now=lambda:self.clock, as_timestamp=timestamp,
                    state_attr=lambda e,k:16500 if k=='max' else None)
    def condition(self, c, ctx):
        if isinstance(c,str): return bool(self.render(c,ctx))
        kind=c['condition']
        if kind=='template': return bool(self.render(c['value_template'],ctx))
        if kind=='state': return self.values.get(c['entity_id'])==c['state']
        if kind=='not': return not all(self.condition(x,ctx) for x in c['conditions'])
        raise AssertionError(kind)
    def execute(self, seq, ctx=None):
        ctx = ctx or self.context()
        for item in seq:
            if 'variables' in item:
                for k,v in item['variables'].items(): ctx[k]=self.render(v,ctx)
            elif 'condition' in item:
                if not self.condition(item,ctx): raise Halt()
            elif 'choose' in item:
                for choice in item['choose']:
                    if all(self.condition(c,ctx) for c in choice['conditions']):
                        self.execute(choice['sequence'],ctx); break
                else: self.execute(item.get('default',[]),ctx)
            elif 'if' in item:
                self.execute(item.get('then' if all(self.condition(c,ctx) for c in item['if']) else 'else',[]),ctx)
            elif 'wait_template' in item:
                if not self.render(item['wait_template'],ctx): raise Halt('Simulierter Timeout')
            elif 'delay' in item:
                if self.delay_hook: self.delay_hook(item['delay'])
            elif 'stop' in item: raise Halt(item['stop'])
            elif 'action' in item:
                action=item['action']; target=item.get('target',{}).get('entity_id')
                data=self.render(item.get('data',{}),ctx)
                self.calls.append((action,target,data))
                if action.startswith('script.'):
                    self.execute(PACKAGE['script'][action[7:]]['sequence'],self.context())
                elif action in ['input_boolean.turn_on','input_boolean.turn_off','switch.turn_on','switch.turn_off']:
                    self.values[target]='on' if action.endswith('turn_on') else 'off'
                    if target=='switch.marstek_pv_manager_mindest_soc_nachtladung' and action=='switch.turn_off':
                        self.values['input_boolean.marstek_10_soc_nachtladung']='off'
                elif action.endswith('.set_value'):
                    self.values[target]=str(data['value'])
                    if target=='number.marstek_venus_modbus_entladeleistung_einstellen' and data['value']==0:
                        self.values['sensor.marstek_venus_modbus_ac_leistung']='0'
                elif action=='select.select_option': self.values[target]=data['option']
                elif action=='input_datetime.set_datetime': self.values[target]=data['time']
                elif action in ['button.press','persistent_notification.create']: pass
                else: raise AssertionError(action)
            else: raise AssertionError(item)
    def cycle(self):
        try: self.execute(PACKAGE['script']['solax_netzladung_regelzyklus']['sequence'])
        except Halt: pass
    def power(self): return float(self.values['number.solax_m_remotecontrol_active_power'])

class PackageTests(unittest.TestCase):
    def test_all_templates_compile(self):
        env=Simulation().env
        def visit(x):
            if isinstance(x,str) and ('{{' in x or '{%' in x): env.from_string(x)
            elif isinstance(x,dict):
                for v in x.values(): visit(v)
            elif isinstance(x,list):
                for v in x: visit(v)
        visit(PACKAGE); visit(GUARDED)
    def test_defaults_and_disabled_on_restart(self):
        s=Simulation(); s.values['input_boolean.solax_netzladung_eingerichtet']='off'
        s.execute(PACKAGE['automation'][0]['actions'])
        self.assertEqual(s.values['input_number.solax_netzladung_start_soc'],'8')
        self.assertEqual(s.values['input_number.solax_netzladung_ziel_soc'],'10')
        self.assertEqual(s.values['input_datetime.solax_netzladung_beginn'],'05:00:00')
        self.assertEqual(s.values['input_datetime.solax_netzladung_ende'],'07:00:00')
        self.assertEqual(s.values['input_number.solax_netzladung_leistung'],'3000')
        self.assertIs(PACKAGE['input_boolean']['solax_netzladung_freigabe']['initial'],False)
        self.assertNotIn('initial',PACKAGE['input_number']['solax_netzladung_ziel_soc'])
    def test_start_strictly_under_8(self):
        s=Simulation(); s.values['sensor.solax_m_battery_capacity_2']='8';s.cycle()
        self.assertEqual(s.values['input_boolean.solax_netzladung_aktiv'],'off')
        s.values['sensor.solax_m_battery_capacity_2']='7.9';s.cycle()
        self.assertEqual(s.values['input_boolean.solax_netzladung_aktiv'],'on')
        self.assertEqual(s.values['select.solax_m_remotecontrol_power_control'],'Enabled Battery Control')
    def test_rolling_autorepeat_lease_and_explicit_stop(self):
        s=Simulation();s.cycle()
        self.assertEqual(s.values['number.solax_m_remotecontrol_autorepeat_duration'],'15')
        trigger=next(i for i,c in enumerate(s.calls) if c[0]=='button.press')
        self.assertTrue(any(i<trigger and c[1]=='number.solax_m_remotecontrol_autorepeat_duration' and c[2].get('value')==15 for i,c in enumerate(s.calls)))
        self.assertEqual(s.values['number.solax_m_remotecontrol_duration'],'20')
        s.calls=[];s.values['input_boolean.solax_netzladung_freigabe']='off';s.cycle()
        zero=next(i for i,c in enumerate(s.calls) if c[1]=='number.solax_m_remotecontrol_autorepeat_duration' and c[2].get('value')==0)
        disabled=next(i for i,c in enumerate(s.calls) if c[1]=='select.solax_m_remotecontrol_power_control' and c[2].get('option')=='Disabled')
        self.assertLess(zero,disabled)
    def test_marstek_stopped_before_solax_trigger(self):
        s=Simulation();s.cycle()
        trigger=next(i for i,c in enumerate(s.calls) if c[0]=='button.press')
        for entity in ['number.marstek_venus_modbus_ladeleistung_einstellen','number.marstek_venus_modbus_entladeleistung_einstellen']:
            self.assertTrue(any(i<trigger and c[1]==entity and c[2].get('value')==0 for i,c in enumerate(s.calls)))
        for entity in ['switch.marstek_pv_manager_regelung_aktiv','switch.marstek_pv_manager_mindest_soc_nachtladung']:
            self.assertEqual(s.values[entity],'off')
    def test_continue_between_start_and_target(self):
        s=Simulation();s.cycle();s.values['sensor.solax_m_battery_capacity_2']='9';s.cycle()
        self.assertEqual(s.power(),100)
        self.assertEqual(s.values['input_boolean.solax_netzladung_aktiv'],'on')
    def test_at_target_stop_and_restore(self):
        s=Simulation();s.cycle();s.cycle();s.values['sensor.solax_m_battery_capacity_2']='10';s.cycle()
        self.assertEqual(s.values['input_boolean.solax_netzladung_aktiv'],'off')
        self.assertEqual(s.values['select.solax_m_remotecontrol_power_control'],'Disabled')
        self.assertEqual(s.values['number.solax_m_remotecontrol_autorepeat_duration'],'10200.0')
        self.assertEqual(s.values['switch.marstek_pv_manager_regelung_aktiv'],'on')
        self.assertEqual(s.values['switch.marstek_pv_manager_mindest_soc_nachtladung'],'on')
        self.assertEqual(s.values['switch.marstek_pv_manager_notfall_netzladung'],'off')
    def test_disabled_marstek_stays_disabled(self):
        s=Simulation();s.values['switch.marstek_pv_manager_regelung_aktiv']='off';s.cycle()
        s.values['input_boolean.solax_netzladung_freigabe']='off';s.cycle()
        self.assertEqual(s.values['switch.marstek_pv_manager_regelung_aktiv'],'off')
    def test_window_end_and_midnight(self):
        s=Simulation();s.clock=s.clock.replace(hour=7);s.cycle()
        self.assertEqual(s.values['input_boolean.solax_netzladung_aktiv'],'off')
        s.clock=s.clock.replace(hour=6);s.cycle();s.clock=s.clock.replace(hour=7);s.cycle()
        self.assertEqual(s.values['input_boolean.solax_netzladung_aktiv'],'off')
        s.values['input_datetime.solax_netzladung_beginn']='23:00:00'
        s.values['input_datetime.solax_netzladung_ende']='02:00:00'
        s.clock=s.clock.replace(hour=0);s.cycle()
        self.assertEqual(s.values['input_boolean.solax_netzladung_aktiv'],'on')
    def test_invalid_configuration(self):
        for start,target in [(10,10),(11,10)]:
            s=Simulation();s.values['input_number.solax_netzladung_start_soc']=str(start)
            s.values['input_number.solax_netzladung_ziel_soc']=str(target);s.cycle()
            self.assertEqual(s.values['input_boolean.solax_netzladung_aktiv'],'off')
    def test_network_load_reduces_target_and_never_discharge(self):
        s=Simulation();s.cycle()
        for _ in range(40): s.cycle()
        self.assertEqual(s.power(),3000)
        s.values['sensor.solax_m_measured_power']='-6000';s.cycle()
        self.assertEqual(s.power(),1700)
        s.cycle();s.cycle();self.assertEqual(s.power(),0)
    def test_slider_zero_and_lower_power(self):
        s=Simulation();s.cycle()
        for _ in range(10):s.cycle()
        s.values['input_number.solax_netzladung_leistung']='300';s.cycle();self.assertEqual(s.power(),300)
        s.values['input_number.solax_netzladung_leistung']='0';s.cycle();self.assertEqual(s.power(),0)
    def test_missing_or_stale_values_abort(self):
        for stale in [False,True]:
            s=Simulation();s.cycle();s.cycle()
            if stale:s.reports['sensor.solax_m_measured_power']=s.clock-timedelta(seconds=91)
            else:s.values['sensor.solax_m_measured_power']='unavailable'
            s.cycle()
            self.assertEqual(s.values['input_boolean.solax_netzladung_aktiv'],'off')
            self.assertEqual(s.values['input_boolean.solax_netzladung_fehler'],'on')
    def test_foreign_mode_prevents_start(self):
        for entity,value in [('select.solax_m_remotecontrol_power_control','Enabled Grid Control'),('select.solax_m_remotecontrol_power_control_mode','Enabled Grid Control')]:
            s=Simulation();s.values[entity]=value;s.cycle()
            self.assertFalse(any(c[0]=='button.press' for c in s.calls))
    def test_no_discharge_guard(self):
        s=Simulation();s.values['input_boolean.solax_netzladung_aktiv']='on'
        self.assertFalse(all(s.condition(c,s.context()) for c in GUARDED['conditions']))
        self.assertEqual(sum(1 for c in GUARDED['actions'][0]['then'] if c.get('condition')=='template'),2)
    def test_only_remote_solax_writes(self):
        s=Simulation();s.cycle();s.cycle();s.values['input_boolean.solax_netzladung_freigabe']='off';s.cycle()
        for action,target,_ in s.calls:
            if target and target.startswith(('select.solax_m_','number.solax_m_','button.solax_m_')):
                self.assertIn('solax_m_remotecontrol_',target)
    def test_saved_no_discharge_restored(self):
        s=Simulation();s.values['select.solax_m_remotecontrol_power_control']='Enabled No Discharge'
        s.cycle();s.values['sensor.solax_m_battery_capacity_2']='10';s.cycle()
        self.assertEqual(s.values['select.solax_m_remotecontrol_power_control'],'Enabled No Discharge')
        self.assertEqual(s.values['input_text.solax_netzladung_sicherung'],'{}')
    def test_restart_cleanup(self):
        s=Simulation();s.cycle();s.cycle()
        s.values['input_boolean.solax_netzladung_freigabe']='off'
        s.values['input_boolean.solax_netzladung_eingerichtet']='on'
        s.execute(PACKAGE['automation'][0]['actions'])
        self.assertEqual(s.values['input_boolean.solax_netzladung_aktiv'],'off')
    def test_snapshot_within_helper_limit(self):
        s=Simulation();s.cycle()
        self.assertLessEqual(len(s.values['input_text.solax_netzladung_sicherung']),255)
    def test_no_start_when_window_ends_during_preparation(self):
        s=Simulation()
        def cutoff(delay):
            if delay.get('seconds') == 4:s.clock=s.clock.replace(hour=7)
        s.delay_hook=cutoff;s.cycle()
        self.assertFalse(any(c[0]=='button.press' for c in s.calls))
        s.cycle();self.assertEqual(s.values['input_boolean.solax_netzladung_aktiv'],'off')
    def test_no_discharge_cannot_trigger_after_guard_becomes_active(self):
        s=Simulation()
        def lock(delay):
            if delay.get('seconds') == 2:s.values['input_boolean.solax_netzladung_aktiv']='on'
        s.delay_hook=lock
        try:s.execute(GUARDED['actions'])
        except Halt:pass
        self.assertFalse(any(c[0]=='button.press' for c in s.calls))

if __name__=='__main__':unittest.main(verbosity=2)
