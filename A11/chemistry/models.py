from django.db import models
from django.utils import timezone


class SmilesSubmission(models.Model):
    smiles = models.CharField(max_length=500)
    received_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ["-received_at", "-pk"]
        verbose_name = "SMILES submission"
        verbose_name_plural = "SMILES submissions"

    def __str__(self):
        return f"{self.smiles} ({self.received_at.isoformat()})"
