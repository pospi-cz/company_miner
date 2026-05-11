from bs4 import BeautifulSoup
import concurrent.futures
import time
import random


from company import Company
from contact import Contact
from contact import Employee
from contact import Activity

from tor import getResponseData
from tor import logger

import db

def getPageCount(url, socks_port=9050, control_port=9051):
    page = getHtmlData(url, socks_port=socks_port, control_port=control_port)
    if page is not None:
        if page.find('ul', class_='pagination') is not None:
            li_elements = page.find('ul', class_='pagination').find_all('li')
            for li in li_elements:
                span_tag = li.find('span')
                if span_tag and '...' == span_tag.text:
                    next_li = li.find_next_sibling("li")
                    return int(next_li.find('a').text)
    else:
        return None


def saveCompanyData(url, url_param):
    company_page = getHtmlData(
        url,
        socks_port=url_param.get('socks_port', 9050),
        control_port=url_param.get('control_port', 9051),
    )
    if company_page is not None:
        # ctu basic info
        info_elements = company_page.find_all('div', class_='header-left')
        company_data = Company(url=url)
        for info in info_elements:
            name = info.find('span', {'class': 'action-copy', 'data-tooltip': 'Kopírovat oficiální název'})
            if len(name):
                name = info.find('h1')
            ic = info.find('span', {'class': 'action-copy', 'data-tooltip': 'Kopírovat IČ'})
            dic = info.find('span', {'class': 'action-copy', 'data-tooltip': 'Kopírovat DIČ'})
            if ic:
                company_data.ic = ic.text
            if dic:
                company_data.dic = dic.text
            if name:
                company_data.name = name.text
            logger.debug(f'Firma: {company_data.name} - IC: {company_data.ic} - DIC: {company_data.dic}')
        if company_page.find('div', class_='row webs') is not None and company_page.find('div', class_='row webs').find(
                'div', class_='thumbnail') is not None:
            web = company_page.find('div', class_='row webs').find('div', class_='thumbnail').find('a', target='_blank')
            if web and web.has_attr('href'):
                company_data.web = web['href']
        address = company_page.find('div', class_='wrapper-address sm')
        if address and address.find('span', class_='action-copy') and address.find('span', class_='action-copy').has_attr('data-text'):
            company_data.address = address.find('span', class_='action-copy')['data-text']

        # ctu klicove slova
        keywords = company_page.find('div', class_='cloud')
        if keywords:
            keywords = keywords.find_all('h2')
            for keyword in keywords:
                company_data.keywords.append(keyword.text)

        # ctu activity
        activities = company_page.find('div', class_='cinnosti part')
        if activities:
            activities = activities.find_all('div', class_='item')
            for activity in activities:
                parent = activity.find('div', class_='title').text
                company_data.activities.append(Activity(parent))
                childs = activity.find_all('li')
                for child in childs:
                    company_data.activities.append(Activity(child.text.replace("\r", ""), parent.replace("\r", "")))

        # ctu kontakty
        if company_page.find('ul', class_='spojeni') is not None:
            contacts = company_page.find('ul', class_='spojeni').find_all('li')
            for contact in contacts:
                contact_phone = contact.find('i', class_='fa-phone')
                contact_email = contact.find('i', class_='fa-envelope')
                if contact_phone:
                    tel_elem = contact.find('span', {'data-tooltip': 'Kopírovat číslo'})
                    tel = tel_elem['data-text'] if tel_elem and tel_elem.has_attr('data-text') else None
                    desc = contact.find('span', class_='text-sm').text if contact.find('span',
                                                                                       class_='text-sm') else None
                    company_data.contacts.append(Contact(1, tel, desc))
                elif contact_email:
                    company_data.contacts.append(Contact(2, contact.find('a').text))

        # ctu pozice
        employees = company_page.find_all('i', class_='fal fa-user')
        for employee in employees:
            empl = employee.find_parent('li').text.split(' - ')
            if (len(empl) > 1):
                company_data.employees.append(Employee(empl[0], empl[1]))
            elif len(empl) > 0 and len(empl[0]):
                company_data.employees.append(Employee(empl[0]))
        company_data.print()
        company_data.save_to_db(source=1)
        logger.info(f'ID: {company_data.id}     URL: {url}      NAME: {company_data.name}   IC: {company_data.ic}      URL_ID: {url_param['id']}')

def getHtmlData(url, socks_port=9050, control_port=9051):
    response = getResponseData(url, socks_port=socks_port, control_port=control_port)
    if response is None:
        return None
    else:
        return BeautifulSoup(response.text, 'html.parser')


def downSite(url_param):
    socks_port = url_param.get('socks_port', 9050)
    control_port = url_param.get('control_port', 9051)
    page_num = getPageCount(
        url_param['base_url'] + url_param['url'] + '1',
        socks_port=socks_port,
        control_port=control_port,
    )

    for page in range(url_param['start_from'], page_num + 1):
        # for page in range(1, 2):
        logger.info(f'@@ NEW PAGE: {page} url_param_id: {url_param['id']}')
        page_data = getHtmlData(
            url_param['base_url'] + url_param['url'] + str(page),
            socks_port=socks_port,
            control_port=control_port,
        )
        if page_data is not None:
            paging = page_data.find('div', id='containerIAS')
            paging_content = paging.find_all('div', class_=['company-item reg', 'company-item'])
            for company in paging_content:
                if company.find('div', class_='title') is not None:
                    company_a = company.find('div', class_='title').find('a')
                    if company_a and company_a.has_attr('href'):
                        saveCompanyData(url_param['base_url'] + company_a['href'], url_param)


def main():
    db.init_db()
    url_params = [
        {'id': 11, 'base_url': 'https://www.zivefirmy.cz', 'url': '/zabava-kultura_t911?pg=',
         'socks_port': 9050,
         'control_port': 9051, 'start_from': 1},
        {'id': 12, 'base_url': 'https://www.zivefirmy.cz', 'url': '/zdravotnictvi-zdravotni-sluzby-a-technika_t907?pg=',
         'socks_port': 9052,
         'control_port': 9053, 'start_from': 1}
    ]

    """
            {'id': 1, 'base_url': 'https://www.zivefirmy.cz', 'url': '/auto-moto_t897?pg=', 'socks_port': 9050, 'control_port': 9051, 'start_from': 1},
            {'id': 2, 'base_url': 'https://www.zivefirmy.cz', 'url': '/reality_t922?pg=', 'socks_port': 9052, 'control_port': 9053, 'start_from': 1},
            {'id': 3, 'base_url': 'https://www.zivefirmy.cz', 'url': '/sluzby-obchod-prodej_t905?pg=', 'socks_port': 9054, 'control_port': 9055, 'start_from': 1},
            {'id': 4, 'base_url': 'https://www.zivefirmy.cz', 'url': '/urady-sprava_t906?pg=', 'socks_port': 9056,
             'control_port': 9057, 'start_from': 1},
            {'id': 5, 'base_url': 'https://www.zivefirmy.cz', 'url': '/vzdelani-jazyky_t916?pg=', 'socks_port': 9058,
             'control_port': 9059, 'start_from': 1},
            {'id': 6, 'base_url': 'https://www.zivefirmy.cz', 'url': '/zahrada-zemedelstvi-zvirata_t908?pg=', 'socks_port': 9060,
             'control_port': 9061, 'start_from': 1},
            {'id': 7, 'base_url': 'https://www.zivefirmy.cz', 'url': '/finance-ekonomika-pravo_t910?pg=', 'socks_port': 9062,
             'control_port': 9063, 'start_from': 1},
            {'id': 8, 'base_url': 'https://www.zivefirmy.cz', 'url': '/restaurace-ubytovani_t921?pg=', 'socks_port': 9064,
             'control_port': 9065, 'start_from': 1},
            {'id': 9, 'base_url': 'https://www.zivefirmy.cz', 'url': '/stavebnictvi_t903?pg=', 'socks_port': 9066,
             'control_port': 9067, 'start_from': 1},
            {'id': 10, 'base_url': 'https://www.zivefirmy.cz', 'url': '/vypocetni-technika-internet_t904?pg=', 'socks_port': 9068,
             'control_port': 9069, 'start_from': 1},
            {'id': 11, 'base_url': 'https://www.zivefirmy.cz', 'url': '/zabava-kultura_t911?pg=',
             'socks_port': 9068,
             'control_port': 9069, 'start_from': 1},
            {'id': 12, 'base_url': 'https://www.zivefirmy.cz', 'url': '/zdravotnictvi-zdravotni-sluzby-a-technika_t907?pg=',
             'socks_port': 9068,
             'control_port': 9069, 'start_from': 1}
             """

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        results = list(executor.map(downSite, url_params))

if __name__ == '__main__':
    main()