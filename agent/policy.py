"""Atomic admission, provider reservations and evidence-bound ranking cache."""

import hashlib
import json
import os
import re

# The database clock keeps replicas in sync. Day numbers roll over at UTC midnight.
ADMIT = """
local now=redis.call('TIME')
local t=tonumber(now[1])+tonumber(now[2])/1000000
local a=redis.call('HMGET',KEYS[1],'t','left','day','used')
local day=math.floor(t/86400)
local used=tonumber(a[3])==day and tonumber(a[4]) or 0
local burst,rate,quota=tonumber(ARGV[1]),tonumber(ARGV[2]),tonumber(ARGV[3])
local balance=math.min(burst,(tonumber(a[2]) or burst)+math.max(0,t-(tonumber(a[1]) or t))*rate)
if balance<1 or used>=quota then return 0 end
redis.call('HSET',KEYS[1],'t',t,'left',balance-1,'day',day,'used',used+1)
redis.call('EXPIRE',KEYS[1],172800)
return 1
"""
RESERVE = """
local day=math.floor(tonumber(redis.call('TIME')[1])/86400)
local cost=tonumber(ARGV[1])
local a=redis.call('HMGET',KEYS[1],'day','used')
local used=tonumber(a[1])==day and tonumber(a[2]) or 0
if used+cost>tonumber(ARGV[2]) then return 0 end
redis.call('HSET',KEYS[1],'day',day,'used',used+cost)
redis.call('EXPIRE',KEYS[1],172800)
return 1
"""
FAILURE = """
local n=redis.call('INCR',KEYS[1])
if n==1 then redis.call('EXPIRE',KEYS[1],60) end
if n>=3 then redis.call('SET',KEYS[1]..':open',1,'EX',30) end
"""


def token(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


class Policy:
    def __init__(self, client, owner):
        self.db = client
        self.scope = "atlas:v1:" + token(owner)

    def admit(self):
        return self.db.eval(
            ADMIT,
            1,
            self.scope,
            int(os.getenv("ATLAS_BURST", "10")),
            float(os.getenv("ATLAS_RPS", "1")),
            int(os.getenv("ATLAS_DAILY_RUNS", "500")),
        )

    def reserve(self, charge):
        return self.db.eval(
            RESERVE,
            1,
            self.scope + ":spend",
            charge,
            int(os.getenv("ATLAS_DAILY_MICROUSD", "0")),
        )

    def ranking(self, q, claims, feedback, providers):
        # Conservative concept equivalence, preserving order, service IDs and negations.
        aliases = {"failures": "errors", "rollbacks": "reverts", "latency": "delay"}
        words = re.findall(r"\w+|[^\s\w]", q.casefold())
        intent = [aliases.get(w, w) for w in words]
        return self.scope + ":rank:" + token([intent, claims, feedback, providers])
