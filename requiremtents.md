Erstelle ein python script mit den folgenden Anforderung.
1) als eingabe dient der link zum kalendar. als beispiel für das jahr ist dies der link https://www.gemeinde-wolfau.at/index.php/aktuell/termine/kalender/Events%20nach%20Jahr/2027/-
2) als output soll eine in icloud und gmail kalendar importiertbare datei ertellt werden.
3) die termine sollen nur ganztags termine sein ohne erinnerungen. 
4) wenn der termin im link kein ganztagestermin ist soll er in der datei trotzdem ein ganztags termin werden, wobei die uhrzeit als notiz eingetragen wird
4) außerdem soll der inhalt der termin auch als notiz hinzugefügt werden

beispiel zum ausführen:
python wolfau_to_ical.py "https://www.gemeinde-wolfau.at/index.php/aktuell/termine/kalender/Events%20nach%20Jahr/2027/-"