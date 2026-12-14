import cv2

bgr = cv2.imread(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg")
hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
print("vertical x=260")
for y in range(90, 360, 2):
    h, s, v = [int(n) for n in hsv[y, 260]]
    bar = "#" * (v // 5)
    print(f"{y:3d} v={v:3d} s={s:3d} {bar}")

print("\nhorizontal y=125")
for x in range(40, 980, 4):
    h, s, v = [int(n) for n in hsv[125, x]]
    if x % 20 == 0:
        print(f"{x:3d} v={v:3d} s={s:3d}")
