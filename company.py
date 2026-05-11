'''
https://www.zivefirmy.cz/auto-moto_t897
https://www.firmy.cz/detail/13083258-analogstore-cz-broumov.html
https://www.edb.cz/katalog-firem/auto-moto
https://realpython.com/python-web-scraping-practical-introduction/
'''

from datetime import datetime
import re

import db
from tor import logger

from contact import Contact
from contact import Employee
from contact import Activity


class Company:
    def __init__(self, name=None, url=None):
        self.id = None
        self.ic = None
        self.dic = None
        self.name = name
        self.web = None
        self.address = None
        self.contacts = []
        self.employees = []
        self.keywords = []
        self.activities = []
        self.url = url

    def print(self):
        logger.debug(f'Name: {self.name} ; IC: {self.ic} ; DIC: {self.dic} ; WEB: {self.web} ; ADDRESS: {self.address}')
        for contact in self.contacts:
            logger.debug(f'Type: {contact.type} ; Contact: {contact.contact} ; Desc: {contact.description}')
        for employee in self.employees:
            logger.debug(f'Name: {employee.name} ; Position: {employee.position}')
        logger.debug(f'keywords: {', '.join(self.keywords)}')
        for activity in self.activities:
            logger.debug(f'activity: {activity.name} ; parent: {activity.parent}')

    def save_to_db(self, source):
        db_connection = db.connect()
        cursor = db_connection.cursor()

        iquery_company = 'INSERT INTO companies (ic, dic, name, web, updated, data_source, url_data_source) VALUES (?, ?, ?, ?, ?, ?, ?)'
        iquery_contact = 'INSERT INTO contacts (id_company, id_employee, id_address, type, contact, description) VALUES (?, ?, ?, ?, ?, ?)'
        iquery_employee = 'INSERT INTO employees (name, position) VALUES (?, ?)'
        iquery_keyword = 'INSERT INTO keywords (name) VALUES (?)'
        iquery_activity = 'INSERT INTO activities (id_parent, name) VALUES (?, ?)'
        iquery_address = 'INSERT INTO addresses (full_text, street, psc, city) VALUES (?, ?, ?, ?)'
        iquery_address_text_only = 'INSERT INTO addresses (full_text) VALUES (?)'
        iquery_company2activity = 'INSERT INTO company2activity (id_company, id_activity) VALUES (?, ?)'
        iquery_company2keyword = 'INSERT INTO company2keyword (id_company, id_keyword) VALUES (?, ?)'
        iquery_company2address = 'INSERT INTO company2address (id_company, id_address) VALUES (?, ?)'

        try:
# ukladam firmu , pokud uz existuje pridavam k ni dalsi data
            cursor.execute('SELECT id FROM companies WHERE ic=? AND dic=? AND name=? AND data_source=?', (
                self.ic,
                self.dic,
                self.name,
                source
            ))
            row = cursor.fetchone()
            if row:
                self.id = row[0]
            else:
                cursor.execute(iquery_company, (
                    self.ic,
                    self.dic,
                    self.name,
                    self.web,
                    datetime.now().isoformat(sep=' ', timespec='seconds'),
                    source,
                    self.url
                ))
                self.id = cursor.lastrowid

# ukladam adresy k dane firme
            cursor.execute('SELECT id FROM addresses WHERE full_text = ?', (self.address,))
            row = cursor.fetchone()
            id_address = None
            if row:
                id_address = row[0]
            else:
                address_pattern = r"^(.*?\d*(?:\d+)?\w*|.*?),\s*(\d{3} \d{2})\s+(.+)$"
                if self.address is not None:
                    match = re.match(address_pattern, self.address)
                    if match:
                        cursor.execute(iquery_address, (
                            self.address,
                            match.group(1), # ulice
                            match.group(2), # psc
                            match.group(3) # mesto
                        ))
                    else:
                        logger.debug(f' id: {self.id}, address: {self.address} Nepodařilo se rozparsovat adresu.')
                        cursor.execute(iquery_address_text_only, (self.address,))
                    id_address = cursor.lastrowid

            cursor.execute(iquery_company2address, (
                self.id,
                id_address
            ))
            for employee in self.employees:
                cursor.execute(iquery_employee, (
                    employee.name,
                    employee.position
                ))
                employee.id = cursor.lastrowid

            for contact in self.contacts:
                employee = next((e for e in self.employees if e.position == contact.description), None)
                cursor.execute(iquery_contact, (
                    self.id,
                    employee.id if employee is not None else None,
                    id_address,
                    contact.type,
                    contact.contact,
                    contact.description
                ))

            for keyword in self.keywords:
                cursor.execute('SELECT id FROM keywords WHERE name = ?', (keyword,))
                row = cursor.fetchone()
                if row:
                    id_keyword = row[0]
                else:
                    cursor.execute(iquery_keyword, (keyword.lower(),))
                    id_keyword = cursor.lastrowid
                cursor.execute(iquery_company2keyword, (
                    self.id,
                    id_keyword
                ))

            for activity in self.activities:
                cursor.execute('SELECT id FROM activities WHERE name = ?', (activity.name,))
                row = cursor.fetchone()
                if row:
                    id_activity = row[0]
                else:
                    if activity.parent is not None:
                        cursor.execute('SELECT id FROM activities WHERE name = ?', (activity.parent,))
                        row = cursor.fetchone()
                        if row:
                            activity.parent = row[0]
                    cursor.execute(iquery_activity, (
                        activity.parent,
                        activity.name.lower()
                    ))
                    id_activity = cursor.lastrowid
                cursor.execute(iquery_company2activity, (
                    self.id,
                    id_activity
                ))

            db_connection.commit()
        except Exception as e:
            db_connection.rollback()
            logger.error(f'Došlo k chybě při ukládání firmy {self.name}: {e}')
        finally:
            cursor.close()
            db_connection.close()
