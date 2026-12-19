"""DPI-scaled, high-contrast checkbox images shared by both field trees."""

import tkinter as tk


def checkbox_image(master, checked, scale):
    image = tk.PhotoImage(master=master, width=round(27 * scale), height=round(22 * scale))

    def rectangle(color, *bounds):
        image.put(color, to=tuple(round(point * scale) for point in bounds))

    rectangle("#285c52" if checked else "#53677b", 1, 1, 21, 21)
    rectangle("#166a54" if checked else "#ffffff", 3, 3, 19, 19)
    if checked == "mixed":
        rectangle("#ffffff", 6, 9, 16, 13)
    elif checked:
        for x, y in ((6, 10), (7, 11), (8, 12), (9, 13), (10, 12),
                     (11, 11), (12, 10), (13, 9), (14, 8), (15, 7)):
            rectangle("#ffffff", x, y, x + 2, y + 2)
    return image

