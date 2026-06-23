
import os
import sys
import shutil
import sqlite3
import mysql.connector

import pandas as pd
import matplotlib.pyplot as plt
import mysql.connector

MYSQL_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "root",
    "port": 3333,
    "database": "cliniquev3",
}
DATALAKE_PATH = "datalake.db"
DUREE_NUIT_MIN = 420
DOSSIER_RAW = "raw"