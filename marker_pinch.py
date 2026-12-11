"""Run with uv run marker_pinch.py and an installed Google Chrome."""

# /// script
# requires-python = ">=3.10"
# dependencies = ["playwright>=1.50,<2"]
# ///
from urllib.request import urlopen

from playwright.sync_api import sync_playwright


def asset(version, filename):
    with urlopen(f"https://unpkg.com/leaflet@{version}/dist/{filename}", timeout=20) as response:
        return response.read().decode("utf-8")


def measure(context, js, css, target):
    page = context.new_page()
    try:
        page.set_content('<meta name="viewport" content="width=device-width, initial-scale=1">'
                         '<style>body{margin:0}#map{height:400px}</style><div id="map"></div>')
        page.add_style_tag(content=css)
        page.add_script_tag(content=js)
        page.evaluate("""() => {
            window.map = L.map('map', {zoomAnimation:false}).setView([51.505,-0.09],13);
            const marker = L.marker(map.getCenter()).addTo(map).bindPopup('Marker');
            window.icon = marker.getElement();
        }""")
        box = page.locator(".leaflet-marker-icon").bounding_box()
        x = round(box["x"] + box["width"] / 2)
        y = round(box["y"] + box["height"] / 2) + (90 if target == "map" else 0)
        hits = page.evaluate("([x,y]) => [-6,6].map(d => document.elementFromPoint(x+d,y) === icon)", [x,y])
        assert hits == [target == "marker"] * 2, (target, hits)
        cdp = context.new_cdp_session(page)
        for i, radius in enumerate((6, 10, 16, 24, 36, 48)):
            points = [{"id": j, "x": x + sign * radius, "y": y} for j, sign in enumerate((-1, 1))]
            cdp.send("Input.dispatchTouchEvent", {"type": "touchMove" if i else "touchStart",
                                                  "touchPoints": points})
            page.evaluate("() => new Promise(requestAnimationFrame)")
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        page.wait_for_function("!map._animatingZoom")
        return page.evaluate("map.getZoom()")
    finally:
        page.close()


if __name__ == "__main__":
    with sync_playwright() as pw, pw.chromium.launch(channel="chrome") as browser:
        print("Chrome", browser.version)
        context = browser.new_context(viewport={"width": 400, "height": 500}, is_mobile=True,
                                      has_touch=True, device_scale_factor=1)
        for version in ("1.7.1", "1.9.4"):
            js, css = asset(version, "leaflet.js"), asset(version, "leaflet.css")
            for target in ("map", "marker"):
                zoom = measure(context, js, css, target)
                print(f"Leaflet {version}, {target}: 13 -> {zoom}")
                if target == "map":
                    assert zoom > 13, "Control gesture failed"
