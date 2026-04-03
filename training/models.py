from django.db import models


class ClassType(models.Model):
    name = models.CharField(max_length=100, unique=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class Course(models.Model):
    training_type = models.OneToOneField(ClassType, on_delete=models.CASCADE)
    inperson_required = models.BooleanField(default=False)
    governing_body = models.CharField(max_length=255, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def classes_count(self):
        return self.classes.count()

    def __str__(self):
        return str(self.training_type)


class TrainingClass(models.Model):
    date = models.DateField()
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='classes')
    association = models.CharField(max_length=255, blank=True)
    instructor = models.CharField(max_length=255, blank=True)
    test_score = models.CharField(max_length=100, blank=True)
    location = models.CharField(max_length=255, blank=True)
    document = models.FileField(upload_to='class_documents/', blank=True, null=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def students_count(self):
        return self.students.count()

    def __str__(self):
        return f"{self.course} - {self.date}"

    class Meta:
        verbose_name = 'Class'
        verbose_name_plural = 'Classes'


class Student(models.Model):
    employee = models.CharField(max_length=255)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='students')
    training_class = models.ForeignKey(TrainingClass, on_delete=models.CASCADE, related_name='students')
    test_score = models.CharField(max_length=100, blank=True)
    verified = models.DateField(blank=True, null=True)
    document = models.FileField(upload_to='student_documents/', blank=True, null=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.employee} - {self.course}"
