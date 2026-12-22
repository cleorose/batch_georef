import importlib
import src.config
import src.georeferencing
import src.index
import src.prep

importlib.reload(src.config)
importlib.reload(src.georeferencing)
importlib.reload(src.index)
importlib.reload(src.prep)