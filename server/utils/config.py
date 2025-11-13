from enum import  StrEnum,auto


class ConfigOptions(StrEnum):
    DATABASE_URL= auto()
    MAX_WORKERS= auto()

class ConfigSettings:
    __instance = None
    @staticmethod
    def get_instance():
        if ConfigSettings.__instance is None:
            ConfigSettings.__instance = ConfigSettings()
        return ConfigSettings.__instance

    def __init__(self ):
        self.__settings ={}
    def set_config(self, settings: dict):
        self.__settings.update(settings)

    def get_setting(self, key, default=None):
        return self.__settings.get(key, default)

    def set_setting(self, key, value):
        self.__settings[key] = value