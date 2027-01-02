"""LOCAL-01, how the trial counts a right answer."""
import unittest
import model_trial as t

class Scores(unittest.TestCase):
    def test_counts_what_was_asked_for(self):
        right = "\n".join(f"{n}. {kind}" for n,(_,kind) in enumerate(t.LINES,1))
        self.assertEqual(t.sorted_right(right),(12,12)); self.assertEqual(t.sorted_right("1 fuel\n2) Fuel\nsome words"),(1,12))
        self.assertEqual(t.summed("Rent is 1,215 from 1 May; boiler 14 March, 8 to 12; 30 days; due 2 April"),(6,6))

    def test_either_date_order_counts_and_a_longer_number_does_not(self):
        self.assertEqual(t.summed("$1,215 on May 1, boiler March 14 at 8am, 30 days, April 2"),(6,6))
        self.assertEqual(t.summed("18:00, 300 days"),(0,6))

if __name__=="__main__": unittest.main()
