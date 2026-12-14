import cv2
from app.db import Store
from app.record import record_screenshot

store = Store()
weapons = r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-0fffe94e-d470-4f70-b45c-3d3889c6307e.jpg"
armor = r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg"
print("weapons", record_screenshot(store, cv2.imread(weapons), "weapon"))
print("armor", record_screenshot(store, cv2.imread(armor), "armor"))
gear = store.list_gear()
print("stored", len(gear))
print("first", gear[-1]["slot"], gear[-1]["stars"], [(line["value"], line["unit"], line["kind"]) for line in gear[-1]["lines"]])
