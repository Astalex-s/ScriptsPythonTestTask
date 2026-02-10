# Проверка email-доменов

Скрипт проверяет список email-адресов: наличие домена, MX-записи и (по желанию) SMTP handshake без отправки письма.

## Установка

```bash
pip install -r requirements.txt
```

Или только зависимость:

```bash
pip install dnspython
```

## Запуск

**Из командной строки — один или несколько адресов:**

```bash
python email_domain_check.py user@example.com admin@site.org
```

**Из файла (по одному email на строку):**

```bash
python email_domain_check.py -f emails.txt
```

**Только проверка MX, без SMTP handshake:**

```bash
python email_domain_check.py -f emails.txt --no-smtp
```

**Таймаут (секунды):**

```bash
python email_domain_check.py -f emails.txt -t 10
```

## Результат

Для каждого адреса выводится одна из строк:

| Статус | Значение |
|--------|----------|
| `домен валиден` | Домен резолвится, есть MX, SMTP handshake успешен (или проверка без SMTP) |
| `домен отсутствует` | Домен не резолвится (NXDOMAIN) |
| `MX-записи отсутствуют или некорректны` | Домен есть, но MX-записей нет или они недоступны |

Формат вывода: `email<TAB>статус`.

## Пример

```text
user@gmail.com     домен валиден
fake@nosuchdomain12345.xyz   домен отсутствует
test@example.com   домен валиден
```

**Примечание:** Многие SMTP-серверы намеренно отвечают «OK» на любой RCPT TO, чтобы не раскрывать существование ящиков. В таких случаях скрипт всё равно считает домен валидным при успешном подключении и ответе сервера.
