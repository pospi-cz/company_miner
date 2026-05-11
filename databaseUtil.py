import re

import db
from tor import logger


def clean_address():
    pattern = r"^(.*?\d*(?:\d+)?\w*|.*?),\s*(\d{3} \d{2})\s+(.+)$"
    db_connection = db.connect()
    cursor = db_connection.cursor()
    try:
        cursor.execute('SELECT id, ic, dic, name, web, address FROM companies')
        rows = cursor.fetchall()
        for row in rows:
            if row[5] is not None:
                cursor.execute('SELECT id FROM addresses WHERE full_text = ?', (row[5],))
                arow = cursor.fetchone()
                id_address = None
                if arow:
                    id_address = arow[0]
                else:
                    match = re.match(pattern, row[5])
                    if match:
                        logger.debug(f'{match.group(1)};{match.group(2)};{match.group(3)}')
                        cursor.execute('INSERT INTO addresses (full_text, street, psc, city) VALUES (?, ?, ?, ?)', (
                            row[5],
                            match.group(1),
                            match.group(2),
                            match.group(3)
                        ))
                        id_address = cursor.lastrowid
                    else:
                        print('Nepodařilo se rozparsovat adresu.')
                        logger.debug(f' id: {row[0]}, address: {row[5]} Nepodařilo se rozparsovat adresu.')
                        cursor.execute('INSERT INTO addresses (full_text) VALUES (?)', (row[5],))
                        id_address = cursor.lastrowid
                cursor.execute('INSERT INTO company2address (id_company, id_address) VALUES (?, ?)', (
                    row[0],
                    id_address
                ))
            else:
                print('NULL')
                logger.debug(f' id: {row[0]}, address: NULL')

        db_connection.commit()
    finally:
        cursor.close()
        db_connection.close()


def clean_companies():
    db_connection = db.connect()
    cursor1 = db_connection.cursor()
    try:
        cursor1.execute('SELECT id, ic, dic, name, web FROM companies')
        rows1 = cursor1.fetchall()
        count = 1
        for row1 in rows1:
            cursor2 = db_connection.cursor()
            cursor2.execute('SELECT id, ic, dic, name, web FROM companies WHERE id<>? AND ic=? AND dic=? AND name=?', (
                row1[0],
                row1[1],
                row1[2],
                row1[3]
            ))
            rows2 = cursor2.fetchall()
            cursor2.close()
            for row2 in rows2:
                cursor3 = db_connection.cursor()
                cursor3.execute(
                    'UPDATE company2keyword SET id_company = ? WHERE id_company = ?', (
                        row1[0],
                        row2[0]
                    ))
                cursor3.execute(
                    'UPDATE company2activity SET id_company = ? WHERE id_company = ?', (
                        row1[0],
                        row2[0]
                    ))
                cursor3.execute(
                    'UPDATE company2address SET id_company = ? WHERE id_company = ?', (
                        row1[0],
                        row2[0]
                    ))
                cursor3.execute(
                    'DELETE FROM companies WHERE id = ?', (
                        row2[0],
                    ))
                cursor3.close()
                #najit zaznamy v addresses a company2address >> employes

                count += 1

        db_connection.commit()
        print(f'Pocet {count}')
    finally:
        cursor1.close()
        db_connection.close()


def getEmptyRecords():
    db_connection = db.connect()
    cursor = db_connection.cursor()
    try:
        cursor.execute('SELECT * FROM companies WHERE name IS NULL')
        return cursor.fetchall()
    finally:
        cursor.close()
        db_connection.close()


if __name__ == '__main__':
    db.init_db()
    clean_companies()
