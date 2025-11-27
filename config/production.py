from .base import Config

class ProductionConfig(Config):
    DEBUG = True
    TESTING = True
