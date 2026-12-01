"""Regression checks on simulated scoring only. Does not write participant data."""
import unittest
from analyse import compare, metricset
from manage import schedule

class StudyChecks(unittest.TestCase):
    def test_disputed_evidence_and_missing_task_cost(self):
        ticket=dict(participant="fixture",kind="formal",cohort="lookup",condition="visual",order="A",priorBand="初识",block=1)
        task=dict(id="lookup-a",answer="fixture",outcome="submitted",elapsedMs=7000,wallMs=7000,marks=[4000,6000],start=1000)
        r={"id":"test","createdAt":1000,"ticket":ticket,"attempts":[task]}
        scores={("test","lookup-a"):[1,1,1,1,1,1,0,0]}
        person,_,_=metricset(r,scores,9000)
        self.assertEqual(person["lookup_sec"],(5+1200)/2)
        self.assertEqual(person["lookup_success"],.5)
        self.assertEqual(person["lookup_evidence"],.5)
        scores["test","lookup-a"][2]=0
        person,_,_=metricset(r,scores,9000)
        self.assertEqual(person["lookup_success"],0)
        self.assertEqual(person["lookup_sec"],1200)

    def test_unseen_and_interrupted_fixed_time(self):
        ticket=dict(participant="fixture",kind="personal",cohort="fixed",condition="visual",order="A")
        base=1_000_000
        phase=dict(id="learn-fixed",outcome="budget-ended",start=base,readyAt=base+200,elapsedMs=480000,wallMs=480230,notes=[])
        tasks=[phase]+[dict(id=item,answer="fixture",outcome="submitted",elapsedMs=8000,wallMs=8000,
                        seen="否" if item.endswith("a") else "是",aid="否",notes=[]) for item in ("fixed-a","fixed-b")]
        r={"id":"x","ticket":ticket,"attempts":tasks,"createdAt":base,"day0Done":base}
        scores={("x","fixed-a"):[1,1,1,1,1,1,0,0],("x","fixed-b"):[1,1,1,1,1,1,0,0]}
        person,_,_=metricset(r,scores,base+10000)
        self.assertEqual(person["fixed_error"],.5)
        self.assertIsNone(person["delayed_transfer"])
        scores["x","fixed-a"]=[0]*8
        person,_,_=metricset(r,scores,base+10000)
        self.assertEqual((person["fixed_error"],person["unaddressed_decisions"],person["explicit_errors"]),(1,2,0))
        phase["wallMs"]=500000
        person,_,_=metricset(r,scores,base+200*3600000)
        self.assertEqual(person["fixed_error"],1)
        self.assertEqual(person["delayed_transfer"],0)

    def test_criterion_requires_recall_and_records_all_cost(self):
        t=dict(participant="fixture",kind="personal",cohort="criterion",condition="text",order="B")
        self.assertEqual(schedule(t)[:3],["c3","c2","c1"])
        ph=lambda i,sec:dict(id=i,elapsedMs=1000*sec,wallMs=1000*sec,outcome="submitted",seen="否",aid="否",answer="fixture")
        r={"id":"r","ticket":t,"createdAt":1000,"attempts":[ph("learn-1",60),ph("c3",30),ph("learn-2",100),ph("c2",45)]}
        scores={("r","c3"):[0,1,1,1,1,1,0,0],("r","c2"):[1,1,1,0,1,1,0,0]}
        p,_,_=metricset(r,scores,9000)
        self.assertEqual((p["criterion_lower_sec"],p["criterion_sec"],p["material_to_pass_sec"]),(90,235,160))

    def test_full_sample_uses_accuracy_guard_for_halving(self):
        # All eight complete blocks report half the error rate but weaker supporting reasoning.
        rows=[dict(cohort="fixed",kind="formal",arm=arm,prior=band,block=block,order=order,
                   fixed_error=.5 if arm=="baseline" else .25,fixed_points=1 if arm=="baseline" else .5)
              for band in ("初识","熟悉") for block in range(1,5) for arm in ("baseline","text","visual") for order in "AB"]
        result=next(c for c in compare(rows) if c["cohort"]=="fixed" and c["reference"]=="baseline" and c["other"]=="visual")
        self.assertTrue(result["fullPlannedSample"])
        self.assertEqual(result["percentile95"]["error_reduction"],[.5,.5])
        self.assertFalse(result["prespecifiedGates"]["error_halved"])

    def test_incomplete_blocks_and_zero_base(self):
        rows=[dict(cohort="fixed",kind="formal",arm=a,prior="初识",block=1,order=o,fixed_error=0)
              for a in ("baseline","text","visual") for o in "AB"]
        select=lambda rows:next(x for x in compare(rows) if x["cohort"]=="fixed" and x["other"]=="visual" and x["reference"]=="baseline")
        self.assertIsNone(select(rows)["estimate"]["error_reduction"])
        self.assertEqual(select(rows[:-1])["matchedParticipants"],0)
        self.assertIsNone(select(rows)["prespecifiedGates"]["error_halved"])

if __name__=="__main__":
    unittest.main()
