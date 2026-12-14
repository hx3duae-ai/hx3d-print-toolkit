import unittest

from hx3d_print_toolkit import PrintQueueJob, schedule_print_queue


class TestPrintQueue(unittest.TestCase):
    def test_dispatches_available_jobs_by_priority_then_due_date(self):
        report = schedule_print_queue([
            PrintQueueJob("A", 4, 0, 4, priority=2),
            PrintQueueJob("B", 3, 0, 10, priority=5),
            PrintQueueJob("C", 2, 5, 6, priority=4),
        ])
        self.assertEqual([job.job_id for job in report.jobs], ["B", "A", "C"])
        self.assertEqual(report.makespan_hours, 9)
        self.assertEqual(report.total_busy_hours, 9)
        self.assertEqual(report.total_idle_hours, 0)
        self.assertEqual(report.missed_deadline_jobs, 2)
        self.assertEqual(report.jobs[-1].tardiness_hours, 3)
        self.assertEqual(report.total_tardiness_hours, 6)

    def test_waits_for_release_when_queue_is_empty(self):
        report = schedule_print_queue([PrintQueueJob("future", 2, release_hour=7)], initial_hour=3)
        self.assertEqual(report.jobs[0].start_hour, 7)
        self.assertEqual(report.total_idle_hours, 4)
        self.assertEqual(report.makespan_hours, 6)

    def test_rejects_duplicate_ids_and_bad_priority(self):
        with self.assertRaises(ValueError):
            schedule_print_queue([PrintQueueJob("A", 1), PrintQueueJob("a", 2)])
        with self.assertRaises(ValueError):
            schedule_print_queue([PrintQueueJob("A", 1, priority=9)])


if __name__ == "__main__":
    unittest.main()
