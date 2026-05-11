class Contact:
    def __init__(self, type = None, contact = None, description = None):
        self.id = None
        self.id_employee = None
        self.type = type
        self.contact = contact
        self.description = description

class Employee:
    def __init__(self, name = None, position = None):
        self.id = None
        self.name = name
        self.position = position

class Activity:
    def __init__(self, name = None, parent = None):
        self.id = None
        self.name = name
        self.parent = parent