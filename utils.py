import os
import json

def load_catalog(path):
    # load catalog json and return dict of sound metadata
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def resource_path(*parts):
    # return a path relative to this file location
    base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, *parts)
