"""
Stands in for the jdl module in a jpy wheel that carries both backends: loads the chosen backend's
real jdl module (see _jpy_select). Only the 'jni' backend uses jdl; the 'ffm' one has a placeholder.
"""
import _jpy_select

_jpy_select.load(__name__)
