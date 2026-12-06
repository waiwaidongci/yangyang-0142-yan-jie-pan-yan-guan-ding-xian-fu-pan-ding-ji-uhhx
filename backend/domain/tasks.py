"""Worker task registrations for the route grading domain."""

from domain.grade_assessment import ASSESSMENT_JOB, calculate

JOBS = {ASSESSMENT_JOB: calculate}
