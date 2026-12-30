"""Monthly electricity cost from average watts: watts x 0.72 x price per kWh (roadmap D1).

  python3 energy.py --price 0.17 desktop=65 other=12

Measure the watts at the wall. A machine you have not measured is unknown, never zero.
"""
import argparse, math

def monthly(watts,price):
    if watts is None: return None
    if not (math.isfinite(watts) and math.isfinite(price)) or watts<0 or price<0: raise ValueError("watts and price cannot be negative")
    return dict(kwh=round(watts*0.72,1),cost=round(watts*0.72*price,2))

def reading(text):
    name,_,watts = text.partition("=")
    if not name or not watts: raise argparse.ArgumentTypeError("write each machine as name=watts, or name=unknown")
    return name,None if watts=="unknown" else float(watts)

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--price",type=float,required=True,help="what one kWh costs, in dollars")
    p.add_argument("machines",nargs="+",type=reading)
    a = p.parse_args(argv)
    for name,watts in a.machines:
        try: m = monthly(watts,a.price)
        except ValueError as e: p.error(str(e))
        print(f"{name}: unknown" if m is None else f"{name}: {m['kwh']} kWh, ${m['cost']:.2f} a month")

if __name__=="__main__": main()
