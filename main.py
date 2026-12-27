#!/usr/bin/env python3
"""Sandbox entrypoint: copy PREDICTED.json to /output/PREDICTED.json.

The live bot is bot.py; it runs on the entrant's own machine and never
inside this sandbox. This file only hands the bind receipt to the grader,
byte for byte, so two runs produce identical output.
"""
import os
import shutil


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    src = "/bot/PREDICTED.json" if os.path.exists("/bot/PREDICTED.json") \
        else os.path.join(here, "PREDICTED.json")
    os.makedirs("/output", exist_ok=True)
    shutil.copyfile(src, "/output/PREDICTED.json")


if __name__ == "__main__":
    main()
