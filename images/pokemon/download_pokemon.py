import requests
import os

pokemon = []
with open("pokemon.csv", "r") as f:
    pokemon = [i.strip().split("\t") for i in f.readlines() if "\t" in i]

for name, _, url in pokemon:
    if name == "-":
        continue
    print(name)
    file_name = f'{name}.png'
    if os.path.isfile(file_name):
        continue
    img_data = requests.get(url).content
    with open(file_name, 'wb') as f:
        f.write(img_data)
