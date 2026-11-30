# Zbiorkom Live 0.1.1 — wersja testowa
Niezależna integracja Home Assistant (docelowo HA 2025.10+). Kopiuj folder `custom_components/zbiorkom_live` do `/config/custom_components/`, zrestartuj HA i dodaj integrację Zbiorkom Live. Każda konfiguracja to jedna tablica; wybierz kilka słupków, aby uzyskać wspólną listę. Można dodawać kolejne instancje. Kolor jest sugerowany na podstawie istniejących instancji. Karta jest rejestrowana automatycznie; po pierwszej konfiguracji odśwież przeglądarkę.

```yaml
type: custom:zbiorkom-live-card
entity: sensor.kilinskiego_tuwima_odjazdy
```
Wybierz rzeczywistą encję w edytorze karty. Ustawienia karty nadpisują ustawienia integracji. Jeżeli automatyczna rejestracja nie zadziała, dodaj zasób `/zbiorkom_live/zbiorkom-live-card.js` jako moduł JavaScript.

Dane: wyłącznie https://api.zbiorkom.live/api6-open/lodz. Domyślni operatorzy: Łódź, Zgierz, Aleksandrów. Odświeżanie co 20 s, wspólny cache. MUK 6 wyświetlana jako 6. Numer taborowy jest przypisywany wyłącznie przy jednoznacznym dopasowaniu operatora, linii, typu, brygady, kierunku, nazwy przystanku i czasu rozkładowego w najbliższych trzech przystankach pojazdu. Dane wyposażenia są orientacyjne na podstawie modelu; brak potwierdzenia oznacza brak ikony. Nie ma jeszcze automatycznego łączenia różnych słupków ani deduplikacji międzyoperatorowej bez potwierdzonego wspólnego kursu. Brak danych nie jest zamieniany na fikcyjne odjazdy.

Nie zweryfikowano działania na żywej instancji HA ; parser sprawdzono na zapisanej rzeczywistej odpowiedzi endpointu 0239. Logotypów nie dołączono (brak pobrania i potwierdzenia licencji). Repozytorium HACS nie zostało opublikowane. Wersja nie zawiera jeszcze zbiorczych sensorów taboru ani mapy.

Test regresji: `python -m unittest discover -s tests -v`. Próbka 30 odjazdów: 20 MPK, 10 MUK, w tym 5 LIVE. Wersja 0.1.1 potwierdza istniejący mechanizm normalizacji, bez zmiany algorytmu.
