#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Проверка email-доменов: MX-записи и SMTP handshake (без отправки письма).
"""

import argparse
import re
import smtplib
import sys
from email.utils import parseaddr

try:
    import dns.resolver
    import dns.exception
except ImportError:
    print("Требуется пакет dnspython. Установите: pip install dnspython")
    sys.exit(1)


# Регулярка для проверки формата email
EMAIL_RE = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")


def get_mx_hosts(domain: str, timeout: float = 5.0) -> list[tuple[int, str]]:
    """
    Возвращает список MX-записей (приоритет, хост) для домена.
    Пустой список — записей нет или домен не резолвится.
    """
    try:
        answers = dns.resolver.resolve(domain, "MX", lifetime=timeout)
        return [(r.preference, str(r.exchange).rstrip(".")) for r in answers]
    except dns.resolver.NXDOMAIN:
        return []  # домен не существует
    except (dns.resolver.NoAnswer, dns.resolver.NoNameservers, dns.exception.DNSException, OSError):
        return []


def domain_resolves(domain: str, timeout: float = 5.0) -> bool:
    """Проверяет, резолвится ли домен (A или AAAA)."""
    try:
        dns.resolver.resolve(domain, "A", lifetime=timeout)
        return True
    except dns.resolver.NXDOMAIN:
        return False
    except (dns.resolver.NoAnswer, dns.resolver.NoNameservers, dns.exception.DNSException, OSError):
        try:
            dns.resolver.resolve(domain, "AAAA", lifetime=timeout)
            return True
        except Exception:
            return False


def smtp_handshake(email: str, mx_host: str, timeout: int = 10) -> bool:
    """
    SMTP handshake: подключение к mx_host и проверка существования пользователя
    через RCPT TO (без отправки письма). Возвращает True, если сервер принял получателя.
    """
    try:
        with smtplib.SMTP(timeout=timeout) as smtp:
            smtp.set_debuglevel(0)
            smtp.connect(mx_host, port=25)
            smtp.ehlo_or_helo_if_needed()
            # Не отправляем письмо — только проверяем RCPT TO
            smtp.mail("verify@example.com")
            code, _ = smtp.rcpt(email)
            smtp.rset()
            return 200 <= code < 300
    except (smtplib.SMTPException, OSError, TimeoutError):
        return False


def check_email(email: str, smtp_check: bool = True, timeout: float = 5.0) -> str:
    """
    Проверяет один email. Возвращает статус:
    - «домен валиден»
    - «домен отсутствует»
    - «MX-записи отсутствуют или некорректны»
    """
    email = email.strip().lower()
    if not EMAIL_RE.match(email):
        return "некорректный формат email"

    _, domain = email.split("@", 1)

    # 1. Есть ли домен вообще (A/AAAA)
    if not domain_resolves(domain, timeout):
        return "домен отсутствует"

    # 2. Есть ли MX-записи
    mx_list = get_mx_hosts(domain, timeout)
    if not mx_list:
        return "MX-записи отсутствуют или некорректны"

    # 3. Сортируем по приоритету и делаем SMTP handshake
    mx_list.sort(key=lambda x: x[0])
    first_mx = mx_list[0][1]

    if smtp_check:
        if smtp_handshake(email, first_mx, timeout=int(timeout) + 5):
            return "домен валиден"
        # Если handshake не прошёл — всё равно считаем домен валидным по MX,
        # но можно трактовать как «MX есть, SMTP недоступен». По ТЗ — «домен валиден» при наличии MX.
    return "домен валиден"


def main():
    parser = argparse.ArgumentParser(
        description="Проверка email-доменов: MX и SMTP handshake (без отправки письма)."
    )
    parser.add_argument(
        "emails",
        nargs="*",
        help="Email-адреса через пробел",
    )
    parser.add_argument(
        "-f", "--file",
        dest="file",
        metavar="PATH",
        help="Файл со списком email (по одному на строку)",
    )
    parser.add_argument(
        "--no-smtp",
        action="store_true",
        help="Только MX, без SMTP handshake",
    )
    parser.add_argument(
        "-t", "--timeout",
        type=float,
        default=5.0,
        metavar="SEC",
        help="Таймаут DNS/подключения в секундах (по умолчанию 5)",
    )
    args = parser.parse_args()

    emails = list(args.emails) if args.emails else []
    if args.file:
        try:
            with open(args.file, "r", encoding="utf-8") as f:
                emails.extend(line.strip() for line in f if line.strip())
        except FileNotFoundError:
            print(f"Ошибка: файл не найден: {args.file}", file=sys.stderr)
            sys.exit(1)
        except OSError as e:
            print(f"Ошибка чтения файла: {e}", file=sys.stderr)
            sys.exit(1)

    if not emails:
        parser.print_help()
        print("\nПример: python email_domain_check.py user@example.com admin@site.org")
        print("        python email_domain_check.py -f emails.txt")
        sys.exit(0)

    smtp_check = not args.no_smtp
    for addr in emails:
        if not addr or addr.startswith("#"):
            continue
        status = check_email(addr, smtp_check=smtp_check, timeout=args.timeout)
        print(f"{addr}\t{status}")


if __name__ == "__main__":
    main()
