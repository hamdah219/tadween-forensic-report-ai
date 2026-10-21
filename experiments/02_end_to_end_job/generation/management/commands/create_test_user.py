import os

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create the one Experiment 02 test user."

    def handle(self, *args, **options):
        username = os.environ["TEST_USERNAME"]
        password = os.environ["TEST_PASSWORD"]
        if User.objects.filter(username=username).exists():
            self.stdout.write("Test user already exists.")
            return
        User.objects.create_user(username=username, password=password)
        self.stdout.write("Created test user.")
