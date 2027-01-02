"""Local preflight. Humans verify linked evidence and authenticated identities."""
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import rules
from rules import identity, mapping

ROOT = Path(__file__).resolve().parent.parent
# A new spec goes beside the others of its kind, not at the end. Then two branches can each add one.
SPECS = {
    'docs/ai/specs/POOL-01.md': ('ebaecbf3a576', 'POOL-01 v1', {'W1','W2','W3','W4','W5','W6','G1','G2','G3','G4','D1','D2','D3'}),
    'docs/ai/SPEC.md#p0-v1--28-december-2026': ('ebaecbf3a576', 'P0 v1', {'FLOW-1','TRACE-1','MEM-1'}),
    'docs/ai/SPEC.md#job-01-v1': ('ebaecbf3a576', 'JOB-01 v1', {'JOB-01a','JOB-01b','JOB-01c'}),
    'docs/ai/specs/JOB-02.md': ('ebaecbf3a576', 'JOB-02 v1', {'JOB-1','JOB-2','JOB-3','JOB-4','JOB-5'}),
    'docs/ai/specs/JOB-03.md': ('ebaecbf3a576', 'JOB-03 v1', {'RULE-1','RULE-2','RULE-3','RULE-4','RULE-5','RULE-6'}),
    'docs/ai/specs/JOB-04.md': ('ebaecbf3a576', 'JOB-04 v2', {'STORE-1','STORE-2','STORE-3','STORE-4','STORE-5','STORE-6','STORE-7','STORE-8'}),
    'docs/ai/specs/JOB-05.md': ('ebaecbf3a576', 'JOB-05 v2', {'LIST-1','LIST-2','LIST-3','LIST-4','LIST-5','LIST-6','LIST-7'}),
    'docs/ai/specs/JOB-06.md': ('1a1a5d32e8a1', 'JOB-06 v2', {'DECIDE-1','DECIDE-2','DECIDE-3','DECIDE-4','DECIDE-5','DECIDE-6','DECIDE-7','DECIDE-8'}),
    'docs/ai/specs/MEM-02.md': ('ebaecbf3a576', 'MEM-02 v1', {'MEM-1','MEM-2','MEM-3','MEM-4'}),
    'docs/ai/specs/INSTALL-01.md': ('ebaecbf3a576', 'INSTALL-01 v1', {'INSTALL-1','INSTALL-2','INSTALL-3','INSTALL-4','INSTALL-5'}),
    'docs/ai/specs/ARCH-01.md': ('ebaecbf3a576', 'ARCH-01 v1', {'ARCH-1','ARCH-2','ARCH-3','ARCH-4'}),
    'docs/ai/specs/AGENT-01.md': ('ebaecbf3a576', 'AGENT-01 v1', {'AGENT-1','AGENT-2','AGENT-3','AGENT-4','AGENT-5'}),
    'docs/ai/specs/DASH-01.md': ('ebaecbf3a576', 'DASH-01 v1', {'DASH-1','DASH-2','DASH-3','DASH-4','DASH-5'}),
    'docs/ai/specs/UI-01.md': ('ebaecbf3a576', 'UI-01 v1', {'UI-1','UI-2','UI-3','UI-4'}),
    'docs/ai/specs/HOME-01.md': ('ebaecbf3a576', 'HOME-01 v1', {'HOME-1','HOME-2','HOME-3','HOME-4','HOME-5'}),
    'docs/ai/specs/GIG-01.md': ('ebaecbf3a576', 'GIG-01 v1', {'GIG-1','GIG-2','GIG-3'}),
    'docs/ai/specs/BURBLE-01.md': ('ebaecbf3a576', 'BURBLE-01 v2', {'JUMP-1','JUMP-2','JUMP-3','JUMP-4','JUMP-5'}),
    'docs/ai/specs/BURBLE-03.md': ('59a120715498', 'BURBLE-03 v2', {'DZVIEW-1','DZVIEW-2','DZVIEW-3','DZVIEW-4','DZVIEW-5','DZVIEW-6','DZVIEW-7','DZVIEW-8'}),
    'docs/ai/specs/BURBLE-04.md': ('ed3f9d89bfaf', 'BURBLE-04 v1', {'BOARD-1','BOARD-2','BOARD-3','BOARD-4','BOARD-5','BOARD-6'}),
    'docs/ai/specs/BURBLE-05.md': ('22f4ba4977c8', 'BURBLE-05 v1', {'DIR-1','DIR-2','DIR-3','DIR-4','DIR-5','DIR-6','DIR-7','DIR-8'}),
    'docs/ai/specs/BURBLE-06.md': ('78be5e73ac17', 'BURBLE-06 v1', {'LOADS-1','LOADS-2','LOADS-3','LOADS-4','LOADS-5','LOADS-6','LOADS-7'}),
    'docs/ai/specs/BURBLE-02.md': ('ab8131d0517d', 'BURBLE-02 v4', {'SKY-1','SKY-2','SKY-3','SKY-4','SKY-5','SKY-6','SKY-7'}),
    'docs/ai/specs/GIG-03.md': ('ebaecbf3a576', 'GIG-03 v1', {'SCREEN-1','SCREEN-2','SCREEN-3','SCREEN-4','SCREEN-5','SCREEN-6'}),
    'docs/ai/specs/GIG-02.md': ('ebaecbf3a576', 'GIG-02 v1', {'SHIFT-1','SHIFT-2','SHIFT-3','SHIFT-4','SHIFT-5'}),
    'docs/ai/specs/NOTES-01.md': ('53c6a8613e46', 'NOTES-01 v1', {'NOTE-1','NOTE-2','NOTE-3','NOTE-4','NOTE-5','NOTE-6','NOTE-7','NOTE-8','NOTE-9'}),
    'docs/ai/specs/NET-01.md': ('ebaecbf3a576', 'NET-01 v2', {'NET-1','NET-2','NET-3','NET-4','NET-5'}),
    'docs/ai/specs/NET-02.md': ('8e5d468a4785', 'NET-02 v2', {'NEXT-1','NEXT-2','NEXT-3','NEXT-4','NEXT-5','NEXT-6','NEXT-7'}),
    'docs/ai/specs/INCOME-01.md': ('ebaecbf3a576', 'INCOME-01 v1', {'INCOME-1','INCOME-2','INCOME-3','INCOME-4'}),
    'docs/ai/specs/SERV-01.md': ('ebaecbf3a576', 'SERV-01 v2', {'SERV-1','SERV-2','SERV-3','SERV-4','SERV-5','SERV-6'}),
    'docs/ai/specs/SERV-02.md': ('ebaecbf3a576', 'SERV-02 v1', {'SALERT-1','SALERT-2','SALERT-3','SALERT-4'}),
    'docs/ai/specs/SERV-03.md': ('ebaecbf3a576', 'SERV-03 v1', {'SREAD-1','SREAD-2','SREAD-3','SREAD-4'}),
    'docs/ai/specs/SERV-04.md': ('ebaecbf3a576', 'SERV-04 v2', {'USE-1','USE-2','USE-3'}),
    'docs/ai/specs/FUEL-01.md': ('ebaecbf3a576', 'FUEL-01 v3', {'FUEL-1','FUEL-2','FUEL-3','FUEL-4','FUEL-5','FUEL-6','FUEL-7'}),
    'docs/ai/specs/CREW-01.md': ('ebaecbf3a576', 'CREW-01 v2', {'CREW-1','CREW-2','CREW-3','CREW-4','CREW-5','CREW-6'}),
    'docs/ai/specs/LOOP-01.md': ('ebaecbf3a576', 'LOOP-01 v2', {'LOOP-1','LOOP-2','LOOP-3','LOOP-4','LOOP-5','LOOP-6'}),
    'docs/ai/specs/MAP-01.md': ('ebaecbf3a576', 'MAP-01 v1', {'MAP-1','MAP-2','MAP-3','MAP-4','MAP-5'}),
    'docs/ai/specs/MAP-02.md': ('ebaecbf3a576', 'MAP-02 v1', {'MAP-6','MAP-7','MAP-8','MAP-9','MAP-10'}),
    'docs/ai/specs/MAP-03.md': ('ebaecbf3a576', 'MAP-03 v1', {'MAP-11','MAP-12'}),
    'docs/ai/specs/CREW-02.md': ('ebaecbf3a576', 'CREW-02 v1', {'CREW-7','CREW-8','CREW-9'}),
    'docs/ai/specs/CHECK-01.md': ('ebaecbf3a576', 'CHECK-01 v1', {'CHECK-1','CHECK-2','CHECK-3','CHECK-4'}),
    'docs/ai/specs/FUEL-02.md': ('ebaecbf3a576', 'FUEL-02 v1', {'FUEL-10','FUEL-11','FUEL-12'}),
    'docs/ai/specs/FUEL-03.md': ('defeff22920c', 'FUEL-03 v1', {'FUEL-20','FUEL-21','FUEL-22','FUEL-23','FUEL-24'}),
    'docs/ai/specs/GIVE-01.md': ('ebaecbf3a576', 'GIVE-01 v1', {'GIVE-1','GIVE-2','GIVE-3'}),
    'docs/ai/specs/READ-01.md': ('ebaecbf3a576', 'READ-01 v1', {'READ-1','READ-2','READ-3'}),
    'docs/ai/specs/OWN-01.md': ('ebaecbf3a576', 'OWN-01 v1', {'OWN-1','OWN-2','OWN-3','OWN-4','OWN-5'}),
    'docs/ai/specs/OWN-02.md': ('ebaecbf3a576', 'OWN-02 v1', {'OWN-6','OWN-7','OWN-8'}),
    'docs/ai/specs/OWN-03.md': ('ebaecbf3a576', 'OWN-03 v1', {'OWN-9','OWN-10','OWN-11','OWN-12'}),
    'docs/ai/specs/OWN-04.md': ('ebaecbf3a576', 'OWN-04 v1', {'OWN-13','OWN-14','OWN-15'}),
    'docs/ai/specs/BOX-01.md': ('ebaecbf3a576', 'BOX-01 v1', {'BOX-1','BOX-2','BOX-3','BOX-4'}),
    'docs/ai/specs/BOX-02.md': ('3c3924c49244', 'BOX-02 v3', {'BOX-5','BOX-6','BOX-7','BOX-8','BOX-9','BOX-10','BOX-11'}),
    'docs/ai/specs/GATE-01.md': ('df5bd388be83', 'GATE-01 v3', {'GATE-1','GATE-2','GATE-3','GATE-4','GATE-5','GATE-6'}),
    'docs/ai/specs/GATE-02.md': ('73446b87a58c', 'GATE-02 v1', {'GATE-7','GATE-8','GATE-9'}),
    'docs/ai/specs/TEAM-01.md': ('5b8eb59acc9d', 'TEAM-01 v1', {'TEAM-1','TEAM-2','TEAM-3','TEAM-4','TEAM-5','TEAM-6','TEAM-7','TEAM-8','TEAM-9','TEAM-10'}),
    'docs/ai/specs/TEAM-02.md': ('9cc7b66996e3', 'TEAM-02 v1', {'SHOWN-1','SHOWN-2','SHOWN-3','SHOWN-4','SHOWN-5'}),
    'docs/ai/specs/ADVISE-01.md': ('5b8eb59acc9d', 'ADVISE-01 v1', {'ADV-1','ADV-2','ADV-3','ADV-4','ADV-5','ADV-6','ADV-7','ADV-8'}),
    'docs/ai/specs/PROOF-01.md': ('bfe986671719', 'PROOF-01 v2', {'PROOF-1','PROOF-2','PROOF-3','PROOF-4'}),
    'docs/ai/specs/OWNER-01.md': ('e45b2a793cbd', 'OWNER-01 v1', {'POWN-1','POWN-2','POWN-3','POWN-4','POWN-5','POWN-6','POWN-7','POWN-8','POWN-9','POWN-10'}),
    'docs/ai/specs/TEAM-03.md': ('26e899611418', 'TEAM-03 v1', {'REAL-1','REAL-2','REAL-3','REAL-4','REAL-5','REAL-6','REAL-7','REAL-8'}),
    'docs/ai/specs/LINE-01.md': ('bc572fa93ea4', 'LINE-01 v1', {'LINE-1','LINE-2','LINE-3','LINE-4','LINE-5'}),
    'docs/ai/specs/LINE-02.md': ('6ec9666b28a5', 'LINE-02 v1', {'DESIGN-1','DESIGN-2','DESIGN-3','DESIGN-4','DESIGN-5'}),
    'docs/ai/specs/LINE-03.md': ('294d78b14f02', 'LINE-03 v1', {'FIRST-1','FIRST-2','FIRST-3','FIRST-4','FIRST-5','FIRST-6'}),
    'docs/ai/specs/LINE-04.md': ('b891ad03c4c7', 'LINE-04 v1', {'PULL-1','PULL-2','PULL-3','PULL-4','PULL-5','PULL-6','PULL-7'}),
    'docs/ai/specs/STICK-01.md': ('fe43336a92b3', 'STICK-01 v1', {'STICK-1','STICK-2','STICK-3','STICK-4','STICK-5','STICK-6'}),
    'docs/ai/specs/GATE-03.md': ('7538ee3b22cd', 'GATE-03 v2', {'GATE-10','GATE-11','GATE-12','GATE-13'}),
    'docs/ai/specs/FIN-01.md': ('ebaecbf3a576', 'FIN-01 v2', {'LEDGER-1','LEDGER-2','LEDGER-3','LEDGER-4','LEDGER-5','LEDGER-6','LEDGER-7','LEDGER-8'}),
    'docs/ai/specs/FIN-02.md': ('ebaecbf3a576', 'FIN-02 v1', {'SUM-1','SUM-2','SUM-3','SUM-4','SUM-5','SUM-6','SUM-7','SUM-8'}),
    'docs/ai/specs/FIN-04.md': ('de8945af62fd', 'FIN-04 v1', {'PLANPAGE-1','PLANPAGE-2','PLANPAGE-3','PLANPAGE-4','PLANPAGE-5','PLANPAGE-6'}),
    'docs/ai/specs/FIN-03.md': ('795f221f459f', 'FIN-03 v4', {'PLAN-1','PLAN-2','PLAN-3','PLAN-4','PLAN-5','PLAN-6','PLAN-7','PLAN-8'}),
    'docs/ai/specs/JOB-07.md': ('11859b2d8459', 'JOB-07 v5', {'FETCH-1','FETCH-2','FETCH-3','FETCH-4','FETCH-5','FETCH-6','FETCH-7','FETCH-8','FETCH-9','FETCH-10','FETCH-11','FETCH-12','FETCH-13','FETCH-14','FETCH-15','FETCH-16'}),
    'docs/ai/specs/FIN-06.md': ('2b0af2b7b864', 'FIN-06 v1', {'BANK-1','BANK-2','BANK-3','BANK-4','BANK-5','BANK-6','BANK-7'}),
    'docs/ai/specs/FIN-07.md': ('be0bc444d35c', 'FIN-07 v1', {'EDIT-1','EDIT-2','EDIT-3','EDIT-4','EDIT-5','EDIT-6','EDIT-7','EDIT-8'}),
    'docs/ai/specs/FIN-12.md': ('81c0eed81768', 'FIN-12 v3', {'GAP-1','GAP-2','GAP-3','GAP-4','GAP-5','GAP-6','GAP-7','GAP-8','GAP-9'}),
    'docs/ai/specs/FIN-08.md': ('df4a2a3a749e', 'FIN-08 v2', {'PACE-1','PACE-2','PACE-3','PACE-4','PACE-5','PACE-6','PACE-7'}),
    'docs/ai/specs/FIN-09.md': ('73c79275828f', 'FIN-09 v1', {'PACEVIEW-1','PACEVIEW-2','PACEVIEW-3','PACEVIEW-4','PACEVIEW-5','PACEVIEW-6'}),
    'docs/ai/specs/FIN-10.md': ('1026215f367b', 'FIN-10 v1', {'RECORD-1','RECORD-2','RECORD-3','RECORD-4','RECORD-5','RECORD-6'}),
    'docs/ai/specs/FIN-14.md': ('5081ff9f3008', 'FIN-14 v1', {'TRAVEL-1','TRAVEL-2','TRAVEL-3','TRAVEL-4'}),
    'docs/ai/specs/FIN-15.md': ('99343f26533d', 'FIN-15 v1', {'ONWARD-1','ONWARD-2','ONWARD-3','ONWARD-4','ONWARD-5'}),
    'docs/ai/specs/FIN-16.md': ('66f2e5c87932', 'FIN-16 v1', {'BALANCE-1','BALANCE-2','BALANCE-3','BALANCE-4','BALANCE-5','BALANCE-6'}),
    'docs/ai/specs/FIN-17.md': ('6e3529af33c8', 'FIN-17 v2', {'ENDDAY-1','ENDDAY-2','ENDDAY-3','ENDDAY-4','ENDDAY-5','ENDDAY-6','ENDDAY-7','ENDDAY-8'}),
    'docs/ai/specs/FIN-13.md': ('7026443348d3', 'FIN-13 v1', {'LOANEDIT-1','LOANEDIT-2','LOANEDIT-3','LOANEDIT-4','LOANEDIT-5','LOANEDIT-6'}),
    'docs/ai/specs/FIN-11.md': ('78b333b19e56', 'FIN-11 v2', {'LOAN-1','LOAN-2','LOAN-3','LOAN-4','LOAN-5','LOAN-6','LOAN-7','LOAN-8'}),
    'docs/ai/specs/SUBS-01.md': ('90c26f90de82', 'SUBS-01 v2', {'SUBS-1','SUBS-2','SUBS-3','SUBS-4','SUBS-5','SUBS-6','SUBS-7'}),
    'docs/ai/specs/SUBS-02.md': ('e84a4f2e9130', 'SUBS-02 v1', {'SUBSVIEW-1','SUBSVIEW-2','SUBSVIEW-3','SUBSVIEW-4','SUBSVIEW-5','SUBSVIEW-6','SUBSVIEW-7'}),
    'docs/ai/specs/FIN-05.md': ('ebaecbf3a576', 'FIN-05 v1', {'FINVIEW-1','FINVIEW-2','FINVIEW-3','FINVIEW-4','FINVIEW-5','FINVIEW-6','FINVIEW-7'}),
    'docs/ai/specs/SIGN-01.md': ('ebaecbf3a576', 'SIGN-01 v1', {'SIGN-1','SIGN-2','SIGN-3','SIGN-4','SIGN-5','SIGN-6'}),
    'docs/ai/specs/CHAT-01.md': ('ebaecbf3a576', 'CHAT-01 v1', {'CHAT-1','CHAT-2','CHAT-3','CHAT-4','CHAT-5','CHAT-6','CHAT-7'}),
    'docs/ai/specs/CHAT-02.md': ('ebaecbf3a576', 'CHAT-02 v1', {'CHAT-8','CHAT-9','CHAT-10','CHAT-11'}),
    'docs/ai/specs/DEV-01.md': ('be231c65a972', 'DEV-01 v2', {'DEV-1','DEV-2','DEV-3','DEV-4','DEV-5','DEV-6','DEV-7','DEV-8','DEV-9'}),
    'docs/ai/specs/ALERT-01.md': ('d5d612fdf4e2', 'ALERT-01 v1', {'PUSH-1','PUSH-2','PUSH-3','PUSH-4','PUSH-5','PUSH-6','PUSH-7','PUSH-8'}),
    'docs/ai/specs/ALERT-02.md': ('d594122a7c44', 'ALERT-02 v1', {'OFF-1','OFF-2','OFF-3','OFF-4','OFF-5','OFF-6','OFF-7'}),
    'docs/ai/specs/SERV-05.md': ('d5d612fdf4e2', 'SERV-05 v1', {'KEEP-1','KEEP-2','KEEP-3','KEEP-4','KEEP-5','KEEP-6'}),
    'docs/ai/specs/JOB-09.md': ('4182880bb0b3', 'JOB-09 v2', {'RATE-1','RATE-2','RATE-3','RATE-4','RATE-5','RATE-6','RATE-7'}),
    'docs/ai/specs/INCOME-02.md': ('d5d612fdf4e2', 'INCOME-02 v1', {'RESALE-1','RESALE-2','RESALE-3','RESALE-4','RESALE-5','RESALE-6','RESALE-7','RESALE-8'}),
    'docs/ai/specs/INCOME-03.md': ('210b83bd4e8f', 'INCOME-03 v1', {'SHARE-1','SHARE-2','SHARE-3','SHARE-4','SHARE-5','SHARE-6'}),
    'docs/ai/specs/INCOME-04.md': ('03c204900f32', 'INCOME-04 v1', {'STORE-1','STORE-2','STORE-3','STORE-4','STORE-5','STORE-6','STORE-7'}),
    'docs/ai/specs/INCOME-05.md': ('970b98937c4a', 'INCOME-05 v1', {'AUCTION-1','AUCTION-2','AUCTION-3','AUCTION-4','AUCTION-5','AUCTION-6','AUCTION-7'}),
    'docs/ai/specs/FOOD-01.md': ('7a430f4fbcf9', 'FOOD-01 v1', {'FOOD-1','FOOD-2','FOOD-3','FOOD-4','FOOD-5','FOOD-6','FOOD-7','FOOD-8','FOOD-9','FOOD-10','FOOD-11'}),
    'docs/ai/specs/INCOME-06.md': ('17305f0678db', 'INCOME-06 v1', {'EXP-1','EXP-2','EXP-3','EXP-4','EXP-5','EXP-6','EXP-7','EXP-8'}),
    'docs/ai/specs/INCOME-07.md': ('540ed44b19ae', 'INCOME-07 v1', {'LAB-1','LAB-2','LAB-3','LAB-4','LAB-5','LAB-6','LAB-7'}),
    'docs/ai/specs/ORBIT-01.md': ('4cd93c7a30b6', 'ORBIT-01 v1', {'ORB-1','ORB-2','ORB-3','ORB-4','ORB-5','ORB-6','ORB-7','ORB-8','ORB-9','ORB-10','ORB-11','ORB-12','ORB-13','ORB-14','ORB-15','ORB-16','ORB-17'}),
    'docs/ai/specs/PAGE-01.md': ('caba55c1e96b', 'PAGE-01 v1', {'REAL-1','REAL-2','REAL-3','REAL-4','REAL-5','REAL-6','REAL-7','REAL-8'}),
    'docs/ai/specs/SAFE-01.md': ('caba55c1e96b', 'SAFE-01 v1', {'SAFE-1','SAFE-2','SAFE-3','SAFE-4','SAFE-5','SAFE-6','SAFE-7','SAFE-8'}),
    'docs/ai/specs/JOB-10.md': ('36dbf625336d', 'JOB-10 v2', {'WORDS-1','WORDS-2','WORDS-3','WORDS-4','WORDS-5','WORDS-6','WORDS-7','WORDS-8'}),
    'docs/ai/specs/SAFE-02.md': ('defeff22920c', 'SAFE-02 v1', {'OFF-1','OFF-2','OFF-3','OFF-4','OFF-5','OFF-6','OFF-7','OFF-8'}),
    'docs/ai/specs/SAFE-03.md': ('285245934fa7', 'SAFE-03 v2', {'WATCH-1','WATCH-2','WATCH-3','WATCH-4','WATCH-5','WATCH-6','WATCH-7'}),
    'docs/ai/specs/SAFE-04.md': ('1a56581fac49', 'SAFE-04 v2', {'DRIVE-1','DRIVE-2','DRIVE-3','DRIVE-4','DRIVE-5','DRIVE-6','DRIVE-7','DRIVE-8','DRIVE-9'}),
    'docs/ai/specs/MON-01.md': ('9a09fae7d020', 'MON-01 v1', {'MON-1','MON-2','MON-3','MON-4','MON-5','MON-6'}),
    'docs/ai/specs/LIVE-01.md': ('ddeeef33a7da', 'LIVE-01 v2', {'LIVE-1','LIVE-2','LIVE-3','LIVE-4','LIVE-5','LIVE-6','LIVE-7'}),
    'docs/ai/specs/SAFE-05.md': ('126f411bc4af', 'SAFE-05 v1', {'TIMER-1','TIMER-2','TIMER-3','TIMER-4','TIMER-5','TIMER-6'}),
    'docs/ai/specs/SAFE-06.md': ('e7b35ce', 'SAFE-06 v1', {'HARD-1','HARD-2','HARD-3','HARD-4','HARD-5','HARD-6','HARD-7','HARD-8','HARD-9','HARD-10','HARD-11','HARD-12','HARD-13'}),
    'docs/ai/specs/JOB-12.md': ('9b2eb2b2e556', 'JOB-12 v1', {'DAY-1','DAY-2','DAY-3','DAY-4','DAY-5','DAY-6','DAY-7','DAY-8','DAY-9','DAY-10','DAY-11'}),
    'docs/ai/specs/JOB-15.md': ('ec3899071eca', 'JOB-15 v2', {'GONE-1','GONE-2','GONE-3','GONE-4','GONE-5','GONE-6','GONE-7','GONE-8','GONE-9','GONE-10'}),
    'docs/ai/specs/JOB-17.md': ('2d5a5c0e4049', 'JOB-17 v1', {'AGAIN-1','AGAIN-2','AGAIN-3','AGAIN-4','AGAIN-5','AGAIN-6','AGAIN-7','AGAIN-8'}),
    'docs/ai/specs/JOB-13.md': ('a5d6e9d223b5', 'JOB-13 v1', {'LIM-1','LIM-2','LIM-3','LIM-4','LIM-5','LIM-6','LIM-7','LIM-8','LIM-9'}),
    'docs/ai/specs/JOB-14.md': ('2bad889be350', 'JOB-14 v1', {'APPLY-1','APPLY-2','APPLY-3','APPLY-4','APPLY-5','APPLY-6','APPLY-7','APPLY-8','APPLY-9'}),
    'docs/ai/specs/JOB-16.md': ('1189199e5f6b', 'JOB-16 v1', {'ADD-1','ADD-2','ADD-3','ADD-4','ADD-5','ADD-6','ADD-7','ADD-8'}),
    'docs/ai/specs/JOB-18.md': ('81327a6667e2', 'JOB-18 v1', {'TALK-1','TALK-2','TALK-3','TALK-4','TALK-5','TALK-6','TALK-7','TALK-8','TALK-9','TALK-10','TALK-11','TALK-12'}),
    'docs/ai/specs/JOB-19.md': ('20dcb3935c9e', 'JOB-19 v1', {'RESULT-1','RESULT-2','RESULT-3','RESULT-4','RESULT-5','RESULT-6','RESULT-7','RESULT-8','RESULT-9'}),
    'docs/ai/specs/JOB-20.md': ('b4c860514cab', 'JOB-20 v1', {'PLACE-1','PLACE-2','PLACE-3','PLACE-4','PLACE-5','PLACE-6','PLACE-7','PLACE-8','PLACE-9','PLACE-10','PLACE-11','PLACE-12'}),
    'docs/ai/specs/JOB-21.md': ('6e874e0ec763', 'JOB-21 v1', {'KNOWN-1','KNOWN-2','KNOWN-3','KNOWN-4','KNOWN-5','KNOWN-6','KNOWN-7','KNOWN-8','KNOWN-9'}),
    'docs/ai/specs/JOB-22.md': ('979db6aba1fa', 'JOB-22 v1', {'NEAR-1','NEAR-2','NEAR-3','NEAR-4','NEAR-5','NEAR-6','NEAR-7','NEAR-8','NEAR-9','NEAR-10'}),
    'docs/ai/specs/JOB-23.md': ('79fe2184a3fe', 'JOB-23 v1', {'VIEW-1','VIEW-2','VIEW-3','VIEW-4','VIEW-5','VIEW-6','VIEW-7','VIEW-8','VIEW-9','VIEW-10','VIEW-11'}),
    'docs/ai/specs/JOB-26.md': ('24ed0cfb0202', 'JOB-26 v1', {'OPT-1','OPT-2','OPT-3','OPT-4','OPT-5','OPT-6','OPT-7','OPT-8','OPT-9','OPT-10'}),
    'docs/ai/specs/JOB-28.md': ('28ddb36e10d1', 'JOB-28 v1', {'SERVICE-1','SERVICE-2','SERVICE-3','SERVICE-4','SERVICE-5','SERVICE-6','SERVICE-7'}),
    'docs/ai/specs/JOB-29.md': ('2bb0130da42d', 'JOB-29 v1', {'CAREERS-1','CAREERS-2','CAREERS-3','CAREERS-4','CAREERS-5','CAREERS-6','CAREERS-7','CAREERS-8'}),
    'docs/ai/specs/JOB-31.md': ('673e85af0e82', 'JOB-31 v1', {'RECORD-1','RECORD-2','RECORD-3','RECORD-4','RECORD-5','RECORD-6','RECORD-7','RECORD-8'}),
    'docs/ai/specs/JOB-30.md': ('830a065e09a7', 'JOB-30 v4', {'SCORE-1','SCORE-2','SCORE-3','SCORE-4','SCORE-5','SCORE-6','SCORE-7','SCORE-8','SCORE-9'}),
    'docs/ai/specs/JOB-32.md': ('a55dbc7c753c', 'JOB-32 v3', {'SHOW-1','SHOW-2','SHOW-3','SHOW-4'}),
    'docs/ai/specs/DOCS-02.md': ('4b799bc0815d', 'DOCS-02 v1', {'FOLD-1','FOLD-2','FOLD-3','FOLD-4','FOLD-5','FOLD-6'}),
    'docs/ai/specs/JOB-27.md': ('2a64703e0aa2', 'JOB-27 v1', {'LOOK-1','LOOK-2','LOOK-3','LOOK-4','LOOK-5','LOOK-6','LOOK-7','LOOK-8','LOOK-9','LOOK-10','LOOK-11'}),
    'docs/ai/specs/JOB-24.md': ('580521aaab79', 'JOB-24 v2', {'DRAFT-1','DRAFT-2','DRAFT-3','DRAFT-4','DRAFT-5','DRAFT-6','DRAFT-7','DRAFT-8','DRAFT-9','DRAFT-10','DRAFT-11'}),
    'docs/ai/specs/JOB-25.md': ('efeab71ec9df', 'JOB-25 v1', {'CAREER-1','CAREER-2','CAREER-3','CAREER-4','CAREER-5','CAREER-6','CAREER-7','CAREER-8'}),
    'docs/ai/specs/JOB-11.md': ('3b909e6bb2da', 'JOB-11 v1', {'SITE-1','SITE-2','SITE-3','SITE-4','SITE-5','SITE-6'}),
    'docs/ai/specs/JOB-08.md': ('caba55c1e96b', 'JOB-08 v1', {'MATCH-1','MATCH-2','MATCH-3','MATCH-4','MATCH-5','MATCH-6'}),
    'docs/ai/specs/ONE-01.md': ('caba55c1e96b', 'ONE-01 v1', {'ONE-1','ONE-2','ONE-3','ONE-4','ONE-5','ONE-6'}),
    'docs/ai/specs/FRAME-01.md': ('418fe3323397', 'FRAME-01 v1', {'FRAME-1','FRAME-2','FRAME-3','FRAME-4','FRAME-5','FRAME-6','FRAME-7','SET-1','SET-2','SET-3','SET-4','SET-5'}),
    'docs/ai/specs/SAFARI-01.md': ('c740b48f55b8', 'SAFARI-01 v1', {'SAF-1','SAF-2','SAF-3','SAF-4','SAF-5','SAF-6'}),
    'docs/ai/specs/SPEED-01.md': ('6ef0d81b2e45', 'SPEED-01 v1', {'SPEED-1','SPEED-2','SPEED-3','SPEED-4','SPEED-5','SPEED-6','SPEED-7'}),
    'docs/ai/specs/SPEED-02.md': ('11859b2d8459', 'SPEED-02 v1', {'QUICK-1','QUICK-2','QUICK-3','QUICK-4','QUICK-5'}),
    'docs/ai/specs/SPEED-03.md': ('b22721308f4b', 'SPEED-03 v1', {'YEARS-1','YEARS-2','YEARS-3','YEARS-4','YEARS-5'}),
    'docs/ai/specs/DEPS-01.md': ('9d8545a7911b', 'DEPS-01 v1', {'UPD-1','UPD-2','UPD-3','UPD-4','UPD-5','UPD-6'}),
    'docs/ai/specs/NEWS-01.md': ('e3c0b60d0fa4', 'NEWS-01 v1', {'NEWS-1','NEWS-2','NEWS-3','NEWS-4','NEWS-5','NEWS-6','NEWS-7'}),
    'docs/ai/specs/UPDATE-01.md': ('5dbb9aadb2cb', 'UPDATE-01 v1', {'FRESH-1','FRESH-2','FRESH-3','FRESH-4','FRESH-5','FRESH-6','FRESH-7','FRESH-8','FRESH-9'}),
    'docs/ai/specs/REF-01.md': ('6801a4c6a4b9', 'REF-01 v1', {'REF-1','REF-2','REF-3','REF-4','REF-5'}),
    'docs/ai/specs/DEV-02.md': ('f163fa9014a7', 'DEV-02 v1', {'DEV-10','DEV-11','DEV-12','DEV-13','DEV-14','DEV-15','DEV-16'}),
    'docs/ai/specs/DOCS-01.md': ('a196bb38bb41', 'DOCS-01 v1', {'DOC-1','DOC-2','DOC-3','DOC-4','DOC-5','DOC-6','DOC-7','DOC-8'}),
    'docs/ai/specs/DEV-03.md': ('3d2af021011e', 'DEV-03 v1', {'DEV-17','DEV-18','DEV-19','DEV-20','DEV-21','DEV-22','DEV-23'}),
}


def canonical(commit, repo=ROOT):
    """The full ID of a commit written in short or full form, or None when it does not name exactly one commit."""
    short = identity(commit)
    if not re.fullmatch('[a-f0-9]{12,64}',short):
        return None
    try:
        done = subprocess.run(['git','rev-parse','--verify','--quiet',short+'^{commit}'],
                              cwd=repo,capture_output=True,text=True)
    except OSError:
        return None
    full = done.stdout.strip()
    # A branch or tag can be named like a commit ID, so the answer must start with what was asked.
    return full if done.returncode == 0 and full.startswith(short) else None


def in_history(commit, head, repo=ROOT):
    """True when commit is an earlier commit than head and an ancestor of it in this checkout."""
    commit, head = canonical(commit,repo), canonical(head,repo)
    if not commit or not head or commit == head:
        return False
    return subprocess.run(['git','merge-base','--is-ancestor',commit,head],cwd=repo,capture_output=True).returncode == 0


def section(text, heading):
    """One spec, from its heading to the next one."""
    found = re.search(r'(?ms)^## '+re.escape(str(heading))+r'(?: [^\n]*)?\n(.*?)(?=^## |\Z)',text)
    return found[1].strip() if found else ''


def frozen(spec, repo=ROOT):
    """True when the spec reads the same now as in its baseline commit. Older specs landed with their code, so only
    specs in docs/ai/specs, which are committed alone first, can be compared."""
    base, heading, _ = SPECS.get(str(spec), (None,None,None))
    if not base or not spec.startswith('docs/ai/specs/'):
        return bool(base)
    try:
        # Until 31 December 2026 the specs lay in process/specs.
        for at in (spec,spec.replace('docs/ai/','process/')):
            done = subprocess.run(['git','show',f'{base}:{at}'],cwd=repo,capture_output=True)
            if done.returncode == 0:
                break
        then, today = done.stdout.decode('utf8'), (Path(repo)/spec).read_text(encoding='utf8')
    except (OSError, ValueError):
        return False
    agreed = section(then.replace('\r\n','\n'),heading)
    # A linked file may move to another folder. Its name and all other text may not change.
    bare = lambda text: re.sub(r'\]\((?:\.\./)+(?:[\w-]+/)*',r'](',text)
    return done.returncode == 0 and bool(agreed) and bare(agreed) == bare(section(today,heading))


def evidence(s):
    """What Atlas accepts, and a file must also be in this checkout."""
    if not rules.reference(s):
        return False
    if s.casefold().startswith('https://'):
        return True
    try:
        path = (ROOT/s).resolve()
        return path.is_relative_to(ROOT) and path.is_file()
    except (OSError, ValueError):
        return False


def blockers(record, head, release=False):
    """The shared rules, with the agreed spec looked up in this checkout."""
    name = str(mapping(record).get('spec'))
    base, heading, ids = SPECS.get(name, (None,None,set()))
    spec = ROOT/name.split('#')[0] if ids else ROOT/'missing'
    body = section(spec.read_text(encoding='utf8'),heading) if spec.is_file() else ''
    listed = set(re.findall(r'(?m)^\d+\. ([\w-]+)\. ',body))
    return rules.blockers(record,head,ids,base,listed == ids,evidence,release)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('record', type=Path)
    parser.add_argument('head')
    parser.add_argument('--release', action='store_true')
    args = parser.parse_args()
    try:
        record = json.loads(args.record.read_text(encoding='utf8'))
    except (OSError, ValueError) as error:
        print('Blocked by unreadable record:', error)
        sys.exit(1)
    missing = blockers(record, args.head, args.release)
    if not frozen(mapping(record).get('spec')):
        missing.append('spec differs from its baseline commit')
    if args.release and not in_history(mapping(mapping(record).get('deployment')).get('prior_commit'), args.head):
        missing.append('prior release is not an earlier commit in this history')
    print('Blocked by ' + ', '.join(missing) if missing else 'Record complete for manual verification')
    sys.exit(bool(missing))
