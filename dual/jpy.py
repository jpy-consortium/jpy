"""
Stands in for the jpy module in a jpy wheel that carries both backends. On first import it loads the
chosen backend's real jpy module (see _jpy_select) and puts it in sys.modules['jpy'], so 'import jpy'
gives the real module and this file never runs again in the process.
"""
import _jpy_select

_jpy_select.load(__name__)
