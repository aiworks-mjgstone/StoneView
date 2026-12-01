from django.db import models

class QuoteRequest(models.Model):
    name = models.TextField()
    phone = models.TextField()
    email = models.EmailField()    
    project = models.TextField()
    material = models.TextField()
    description = models.TextField()
    file = models.FileField(upload_to='uploads/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

class EmailRequest(models.Model):
    email = models.EmailField()
    password = models.TextField()