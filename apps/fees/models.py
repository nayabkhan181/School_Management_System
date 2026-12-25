import uuid
from django.conf import settings
from django.db import models


class FeeStructure(models.Model):
    """Monthly or term fee structure per class."""

    academic_class = models.ForeignKey('academics.AcademicClass', on_delete=models.CASCADE, related_name='fee_structures')
    title = models.CharField(max_length=150)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    frequency = models.CharField(max_length=30, default='Monthly')
    description = models.TextField(blank=True)

    def __str__(self):
        return f"{self.academic_class.name} - {self.title} (${self.amount})"


class Fee(models.Model):
    """Individual student fee invoice."""

    class Status(models.TextChoices):
        UNPAID = 'UNPAID', 'Unpaid'
        PARTIAL = 'PARTIAL', 'Partial'
        PAID = 'PAID', 'Paid'

    student = models.ForeignKey('students.StudentProfile', on_delete=models.CASCADE, related_name='fees')
    fee_structure = models.ForeignKey(FeeStructure, on_delete=models.SET_NULL, null=True, blank=True)
    title = models.CharField(max_length=150)
    billing_month = models.CharField(max_length=30, help_text='e.g., December 2026')
    amount_due = models.DecimalField(max_digits=10, decimal_places=2)
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    due_date = models.DateField()
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.UNPAID)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-due_date', '-id']

    @property
    def balance(self):
        return max(self.amount_due - self.amount_paid, 0)

    def update_status(self):
        if self.amount_paid >= self.amount_due:
            self.status = self.Status.PAID
        elif self.amount_paid > 0:
            self.status = self.Status.PARTIAL
        else:
            self.status = self.Status.UNPAID
        self.save(update_fields=['status'])

    def __str__(self):
        return f"{self.student} - {self.title} ({self.status})"


class Payment(models.Model):
    """Payment transaction for a student fee."""

    fee = models.ForeignKey(Fee, on_delete=models.CASCADE, related_name='payments')
    receipt_number = models.CharField(max_length=40, unique=True, default=uuid.uuid4)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_method = models.CharField(max_length=40, default='Cash')
    paid_at = models.DateTimeField(auto_now_add=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['-paid_at']

    def save(self, *args, **kwargs):
        if not self.receipt_number or len(str(self.receipt_number)) > 20:
            self.receipt_number = f"RCP-{uuid.uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.receipt_number} - ${self.amount}"
