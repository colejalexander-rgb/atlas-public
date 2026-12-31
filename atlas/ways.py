"""How an agent's program reaches its provider from this computer: the pretend one, or the provider's own behind a gateway (TEAM-01).

The person who starts the loop says which, once, and that holds for every job until it ends. Nothing here falls back: where the
real program was asked for and something is missing, nothing starts, and where nothing was asked for, only the pretend one runs.
"""
import json, re, sys
from dataclasses import dataclass
from pathlib import Path
import gate
from providers import PROVIDERS, Off, asked

LOOP = ("claude",)      # the providers whose own program a loop may start (TEAM-03). Naming one is a reviewed change. It starts nothing without --real and what only the owner puts on a computer: the network, the sign-in and the switches in Atlas
FAKE = str(Path(__file__).resolve().parent/"fake_provider.py")

@dataclass(frozen=True)
class Ways:
    real:tuple = ()                 # the providers whose own program runs. With any here, nothing pretends
    gate:str|None = None            # the gateway's image
    stand_in:dict|None = None       # the pretend provider that the gateway leads to, for a rehearsal with the pretend program or the provider's own
    truly = property(lambda self:bool(self.real) and self.stand_in is None)      # whether a real AI answers, which Atlas is then told
    def fake(self,provider,mode):
        """The pretend program, or None for the provider's own."""
        if not self.real: return [sys.executable,FAKE,provider,mode]
        if provider not in self.real: raise Off(f"This loop was started for the real {' and '.join(self.real)}, so it starts nothing for {provider}")
    def holds(self,fuel):
        """Why nothing real may start now by the allowance gauge, or None. Atlas lets an owner run without it. A loop with a real program does not."""
        for name in self.real:
            g = next((g for g in fuel if g["provider"]==name),None)
            if not g or not g["enabled"]: return f"The allowance gauge for {name} is switched off, so nothing real starts"
            if not g["may_start"]: return g["why"]
    def options(self,provider,mode):
        """The same as options for isolated.py."""
        fake = self.fake(provider,mode)
        return [*(["--fake",json.dumps(fake)] if fake else []),*(["--gate",self.gate] if self.gate else []),*(["--stand-in",json.dumps(self.stand_in)] if self.stand_in else [])]
    def gateway(self,provider,model=None):
        """What makes a gateway for one check, or None where none is needed."""
        if not self.gate: return None
        sign_in = gate.key(provider)
        return lambda:gate.Gate(self.gate,gate.ROUTES.get(provider),sign_in,self.stand_in,asked(provider,model) if model else None)

def chosen(real,box,image,stand_in=None):
    """What the options of the loop come to. Every missing piece is said before any job is claimed."""
    if stand_in is not None and not image: raise Off("A stand-in is for a rehearsal with a gateway")
    if image and not box: raise Off("A gateway is for a program in a sandbox, so name the sandbox image too")
    if not real:
        if image and stand_in is None: raise Off("The pretend program's gateway leads to a stand-in. Name one")
        return Ways((),image,gate.stand_in(stand_in) if stand_in is not None else None)
    for name in real:
        if name not in PROVIDERS: raise Off(f"{name[:40]!r} is not a provider")
        if name not in LOOP: raise Off(f"The loop may not start {name}'s own program in this version. It runs only by hand. See ACTIVATION.md")
        if not box: raise Off(f"{name}'s own program runs only in a sandbox. Name its image")
        if not image: raise Off(f"{name}'s own program reaches its provider only through a gateway. Name its image")
        signed,route = gate.key(name),gate.ROUTES.get(name)
        if not route or not route.out: raise Off(f"There is no way to {name} in this version")
        if gate.docker("image","inspect",image).returncode: raise Off(f"The gateway {image} is missing or Docker is not running, so nothing starts. See atlas/gate.Dockerfile")
        if stand_in is not None: gate.stand_in(stand_in)
        if not re.fullmatch(gate.MADE_UP+".*" if stand_in is not None else route.signs or "",signed): raise Off(f"The sign-in for {name} is not of the kind that is needed here. See ACTIVATION.md")
        if stand_in is not None: continue      # it leaves by the stand-in's network, not by the provider's
        if gate.docker("network","inspect",route.out).returncode: raise Off(f"The network {route.out} is not on this computer, so nothing starts. See ACTIVATION.md")
    return Ways(tuple(real),image,gate.stand_in(stand_in) if stand_in is not None else None)
