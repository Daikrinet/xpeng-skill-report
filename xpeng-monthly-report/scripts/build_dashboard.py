#!/usr/bin/env python3
"""data.json + assets/template.html -> dashboard HTML autonome.
Usage: python build_dashboard.py data.json sortie.html"""
import sys, os
here = os.path.dirname(os.path.abspath(__file__))
tpl = open(os.path.join(here, '..', 'assets', 'template.html'), encoding='utf-8').read()
data = open(sys.argv[1], encoding='utf-8').read()
open(sys.argv[2], 'w', encoding='utf-8').write(tpl.replace('/*DATA*/', data))
print('OK ->', sys.argv[2])
