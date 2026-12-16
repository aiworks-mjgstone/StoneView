from ipaddress import ip_address

from django.core.management.base import BaseCommand, CommandError

from website.handlers import Handlers


class Command(BaseCommand):
    help = (
        "Lets a blocked IP address use the website again: manage.py unblock_ip 203.0.113.7. "
        "Without an address, lists the addresses that are blocked now."
    )

    def add_arguments(self, parser):
        parser.add_argument("ip", nargs="?", help="The IP address to allow again")

    def handle(self, *args, **options):
        handlers = Handlers()
        if not options["ip"]:
            culprits = handlers.blocked_culprits()
            if not culprits:
                self.stdout.write("No IP address is blocked.")
            for culprit in culprits:
                self.stdout.write(f"{culprit['_id']}  blocked {culprit['blocked_at']:%Y-%m-%d %H:%M} UTC  {culprit['offense']}")
            return
        try:
            ip = str(ip_address(options["ip"].strip()))
        except ValueError:
            raise CommandError(f"{options['ip']} is not an IP address.")
        if not handlers.allow_culprit(ip):
            raise CommandError(f"{ip} is not blocked.")
        self.stdout.write(self.style.SUCCESS(f"{ip} is allowed again."))
