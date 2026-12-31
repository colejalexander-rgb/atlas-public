"""A request to the outside never holds its thread longer than its limit, also when the name lookup hangs. No network is used."""
import asyncio, socket, threading, time, unittest
from unittest.mock import patch
import auctions, bank, job_sources, outside

class Waiting(unittest.TestCase):
    def test_a_name_lookup_that_hangs_ends_with_the_limit(self):
        free = threading.Event(); self.addCleanup(free.set)
        def hang(*a,**kw): free.wait(20); raise socket.gaierror("no such name")
        web = job_sources.Web(60); web.last = 0
        for name,limit,ask,trouble in (("bank",(bank,"LONGEST"),lambda:bank.call("GET","https://made-up.example/"),bank.Trouble),("auctions",(auctions,"LONGEST"),lambda:auctions.fetch("k"),auctions.Trouble),
                ("jobs",(job_sources,"LONGEST"),lambda:web.ask("https://made-up.example/"),job_sources.Trouble)):
            with self.subTest(name), patch.object(socket,"getaddrinfo",hang), patch.object(*limit,.3):
                began = time.monotonic()
                with self.assertRaises(trouble): ask()
                self.assertLess(time.monotonic()-began,8)
    def test_what_it_gives_and_what_goes_wrong_come_through(self):
        async def good(): await asyncio.sleep(0); return 5
        async def bad(): raise KeyError("x")
        self.assertEqual(5,outside.wait(good(),1))
        with self.assertRaises(KeyError): outside.wait(bad(),1)

if __name__=="__main__": unittest.main()
