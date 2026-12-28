#!/bin/sh
# Empties the prototype's own 'kg' database and test datasets. Test use only.
mysql --skip-ssl -hmysql -uroot -p"$MYSQL_PASSWORD" -e "DROP DATABASE IF EXISTS kg" 2>/dev/null
