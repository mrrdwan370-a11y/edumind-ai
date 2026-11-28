"""Demo data: real hand-written quiz content so the app works with no AI key. Safe to run repeatedly."""
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import Role, User
from apps.assessments.models import Question, Quiz
from apps.courses.models import Course, Enrollment, Subject, Topic, TopicPrerequisite
from apps.students.models import StudentProfile
from apps.subscriptions.models import Plan, Subscription
from apps.teachers.models import TeacherProfile
from apps.universities.models import Department, University

PASSWORD = "EduMind-demo-1"

CURRICULUM = {
    "Mathematics": [
        ("Fractions", "Adding, subtracting and simplifying fractions", 1, []),
        ("Decimals and Percentages", "Converting between fractions, decimals and percents", 2, ["Fractions"]),
        ("Linear Equations", "Solving equations in one variable", 3, ["Fractions"]),
        ("Quadratic Equations", "Factoring and the quadratic formula", 4, ["Linear Equations"]),
    ],
    "Biology": [
        ("Cell Structure", "Organelles and their functions", 1, []),
        ("Photosynthesis", "Light reactions and the Calvin cycle", 2, ["Cell Structure"]),
        ("Cellular Respiration", "How cells release energy from glucose", 2, ["Cell Structure"]),
    ],
}

# (topic, qtype, prompt, options, correct, accepted, explanation, difficulty, steps)
QUESTIONS = [
    ("Fractions", "mcq", "What is 1/2 + 1/4?", ["3/4", "2/6", "1/6", "2/4"], "3/4", [], "Convert 1/2 to 2/4, then 2/4 + 1/4 = 3/4.", 1, []),
    ("Fractions", "tf", "1/3 is larger than 1/2.", [], "false", [], "1/3 is about 0.33 and 1/2 is 0.5.", 1, []),
    ("Fractions", "short", "Simplify 6/8.", [], "3/4", ["0.75"], "Divide numerator and denominator by 2.", 2, []),
    ("Fractions", "mcq", "What is 2/3 of 12?", ["6", "8", "9", "4"], "8", [], "12 / 3 = 4, then 4 x 2 = 8.", 2, []),
    ("Fractions", "steps", "Compute 1/3 + 1/6 and show your steps.", [], "1/2", ["0.5"], "Use a common denominator.", 3,
     ["Find a common denominator: 6", "Rewrite 1/3 as 2/6", "Add: 2/6 + 1/6 = 3/6", "Simplify: 3/6 = 1/2"]),
    ("Decimals and Percentages", "mcq", "What is 0.25 as a percentage?", ["25%", "2.5%", "250%", "0.25%"], "25%", [], "Multiply by 100.", 1, []),
    ("Decimals and Percentages", "short", "What is 20% of 150?", [], "30", [], "0.2 x 150 = 30.", 2, []),
    ("Decimals and Percentages", "tf", "3/5 equals 0.6.", [], "true", [], "3 divided by 5 is 0.6.", 2, []),
    ("Linear Equations", "mcq", "Solve: 2x + 3 = 11", ["x = 4", "x = 7", "x = 5", "x = 3"], "x = 4", [], "Subtract 3 to get 2x = 8, then divide by 2.", 2, []),
    ("Linear Equations", "short", "Solve for x: 5x - 10 = 20", [], "6", ["x=6", "x = 6"], "Add 10: 5x = 30. Divide by 5.", 3, []),
    ("Linear Equations", "steps", "Solve 3(x - 2) = 2x + 1 and show your steps.", [], "7", ["x=7", "x = 7"], "Expand, collect x terms.", 4,
     ["Expand: 3x - 6 = 2x + 1", "Subtract 2x: x - 6 = 1", "Add 6: x = 7"]),
    ("Quadratic Equations", "mcq", "What are the roots of x^2 - 5x + 6 = 0?", ["2 and 3", "1 and 6", "-2 and -3", "5 and 6"], "2 and 3", [], "Factor as (x-2)(x-3).", 3, []),
    ("Quadratic Equations", "tf", "A quadratic equation can have at most two real roots.", [], "true", [], "A degree 2 polynomial has at most 2 roots.", 3, []),
    ("Cell Structure", "mcq", "Which organelle produces most of a cell's ATP?", ["Mitochondrion", "Nucleus", "Ribosome", "Golgi apparatus"], "Mitochondrion", [], "Mitochondria carry out aerobic respiration.", 1, []),
    ("Cell Structure", "tf", "Plant cells have a cell wall but animal cells do not.", [], "true", [], "Cell walls are found in plants, fungi and bacteria.", 1, []),
    ("Cell Structure", "short", "Which organelle contains the cell's DNA in eukaryotes?", [], "nucleus", ["the nucleus"], "The nucleus stores genetic material.", 1, []),
    ("Photosynthesis", "mcq", "Where does the Calvin cycle take place?", ["Stroma", "Thylakoid membrane", "Mitochondrial matrix", "Cytoplasm"], "Stroma", [], "The Calvin cycle runs in the stroma of the chloroplast.", 2, []),
    ("Photosynthesis", "short", "Name the gas plants take in for photosynthesis.", [], "carbon dioxide", ["co2"], "CO2 is fixed into sugar.", 1, []),
    ("Cellular Respiration", "mcq", "What are the products of aerobic cellular respiration?", ["CO2, water and ATP", "Glucose and oxygen", "Lactic acid only", "Ethanol and CO2"], "CO2, water and ATP", [], "Glucose + O2 -> CO2 + H2O + ATP.", 2, []),
]


class Command(BaseCommand):
    help = "Create demo universities, users, courses and quizzes."

    @transaction.atomic
    def handle(self, *a, **kw):
        uni, _ = University.objects.get_or_create(name="Demo University")
        dept, _ = Department.objects.get_or_create(university=uni, name="Science")

        def user(email, role, first, **extra):
            u, created = User.objects.get_or_create(email=email, defaults=dict(role=role, first_name=first, **extra))
            if created:
                u.set_password(PASSWORD)
                u.save()
            return u

        admin = user("admin@edumind.test", Role.SUPER_ADMIN, "Admin", is_staff=True, is_superuser=True)
        uadmin = user("uni-admin@edumind.test", Role.UNIVERSITY_ADMIN, "Uma", university=uni)
        teacher = user("teacher@edumind.test", Role.TEACHER, "Tariq", university=uni, department=dept)
        student = user("student@edumind.test", Role.STUDENT, "Sara", university=uni, department=dept)
        student2 = user("student2@edumind.test", Role.STUDENT, "Sam", university=uni, department=dept)
        TeacherProfile.objects.get_or_create(user=teacher)
        for s in (student, student2):
            StudentProfile.objects.get_or_create(user=s)

        topics = {}
        subjects = {}
        for sname, items in CURRICULUM.items():
            subj, _ = Subject.objects.get_or_create(name=sname, department=None)
            subjects[sname] = subj
            for tname, desc, diff, _p in items:
                t, _ = Topic.objects.get_or_create(subject=subj, name=tname, defaults=dict(description=desc, difficulty=diff, order=diff))
                topics[tname] = t
        for items in CURRICULUM.values():
            for tname, _d, _f, prereqs in items:
                for p in prereqs:
                    TopicPrerequisite.objects.get_or_create(topic=topics[tname], prerequisite=topics[p])

        for title, code, subs in (("Foundations of Mathematics", "MATH101", ["Mathematics"]), ("Introduction to Biology", "BIO101", ["Biology"])):
            course, _ = Course.objects.get_or_create(title=title, defaults=dict(code=code, teacher=teacher, university=uni, department=dept,
                                                                              is_published=True, is_public=True, description=f"{title} (demo course)"))
            course.subjects.set([subjects[s] for s in subs])
            quiz, made = Quiz.objects.get_or_create(title=f"{title}: question bank", course=course, defaults=dict(
                created_by=teacher, source="teacher", is_published=True, subject=subjects[subs[0]]))
            if made:
                valid = {t.name for s in subs for t in subjects[s].topics.all()}
                for i, (tn, qt, prompt, opts, correct, acc, expl, diff, steps) in enumerate(q for q in QUESTIONS if q[0] in valid):
                    Question.objects.create(quiz=quiz, topic=topics[tn], qtype=qt, prompt=prompt, options=opts, correct_answer=correct,
                                            accepted_answers=acc, explanation=expl, difficulty=diff, solution_steps=steps, order=i)
            for s in (student, student2):
                Enrollment.objects.get_or_create(student=s, course=course)
        Subscription.objects.get_or_create(university=uni, plan=Plan.objects.get(code="university"),
                                           defaults=dict(provider="manual", status="active"))
        self.stdout.write(self.style.SUCCESS(
            "Demo data ready. Logins (password: %s): admin@edumind.test, uni-admin@edumind.test, teacher@edumind.test, "
            "student@edumind.test, student2@edumind.test" % PASSWORD))
