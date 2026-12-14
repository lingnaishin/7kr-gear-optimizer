from pathlib import Path

import cv2
import numpy as np

out = Path(r"D:\Projects\7kr-gear-optimizer\data\card_crops")

def autocorr_peak(sig, lo, hi):
    sig = sig.astype(np.float32)
    sig = sig - sig.mean()
    corr = np.correlate(sig, sig, mode="full")
    mid = len(corr) // 2
    window = corr[mid + lo : mid + hi]
    lag = int(np.argmax(window)) + lo
    return lag, float(window.max()), float(corr[mid])

def analyze(path, tag):
    bgr = cv2.imread(str(path))
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    roi = gray[90:345, 50:980]
    col_sig = np.abs(cv2.Sobel(roi, cv2.CV_32F, 1, 0, ksize=3)).mean(axis=0)
    row_sig = np.abs(cv2.Sobel(roi, cv2.CV_32F, 0, 1, ksize=3)).mean(axis=1)
    print(tag, "x pitch", autocorr_peak(col_sig, 40, 250))
    print(tag, "y pitch", autocorr_peak(row_sig, 20, 120))
    # save a few candidate cards on a guessed grid
    # armor measured: origin ~(155,92), pitch (160,58), size (150,54)
    if tag == "armor":
        origins = []
        for row in range(6):
            for col in range(5):
                x = 152 + col * 152
                y = 96 + row * 58
                origins.append((x, y))
        for i, (x, y) in enumerate(origins[:5]):
            crop = bgr[y : y + 54, x : x + 148]
            if crop.size == 0:
                continue
            zoom = cv2.resize(crop, (148 * 4, 54 * 4), interpolation=cv2.INTER_NEAREST)
            cv2.imwrite(str(out / f"{tag}_{i}.png"), zoom)
        # also try weapons with same grid — may differ slightly
    if tag == "weapons":
        for i, col in enumerate(range(5)):
            x = 152 + col * 152
            y = 96
            crop = bgr[y : y + 54, x : x + 148]
            zoom = cv2.resize(crop, (148 * 4, 54 * 4), interpolation=cv2.INTER_NEAREST)
            cv2.imwrite(str(out / f"{tag}_{i}.png"), zoom)

analyze(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-00adff01-63f1-4908-8b63-3b87bb250a4e.jpg", "armor")
analyze(r"C:\Users\User\.cursor\projects\d-Projects-7kr-gear-optimizer\assets\image-0fffe94e-d470-4f70-b45c-3d3889c6307e.jpg", "weapons")
