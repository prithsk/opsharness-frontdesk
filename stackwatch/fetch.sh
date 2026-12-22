#!/usr/bin/env bash
# Water-leak complaints from NYC HPD open data (dataset ygpa-z7cr), 2023 onward.
set -e
curl -sSL -o data_leaks.csv "https://data.cityofnewyork.us/resource/ygpa-z7cr.csv?%24select=received_date%2Cbuilding_id%2Capartment%2Cmajor_category%2Cminor_category%2Cspace_type&%24where=major_category%3D%27WATER%20LEAK%27%20AND%20received_date%3E%3D%272023-01-01T00%3A00%3A00%27&%24limit=2000000"
wc -l data_leaks.csv
