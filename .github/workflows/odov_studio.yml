name: ODOV Studio

on:
  workflow_dispatch:
    inputs:
      projecte:
        description: 'Nom del projecte (fitxer studio_<nom>.json). Deixa "prova" per al video de prova'
        required: false
        default: 'prova'
      narrador:
        description: 'Quines versions vols'
        required: false
        type: choice
        options:
          - 'nomes amb narrador'
          - 'nomes sense narrador'
          - 'totes dues'
        default: 'nomes amb narrador'
      projecte_json:
        description: "Projecte sencer en JSON (l'omple l'app; deixa-ho buit si ho fas a ma)"
        required: false
        default: ''

concurrency:
  group: odov-studio
  cancel-in-progress: false

jobs:
  generar:
    runs-on: ubuntu-latest
    timeout-minutes: 120

    permissions:
      contents: write

    steps:
      - name: Checkout codi
        uses: actions/checkout@v4

      - name: Instal·lar dependencies
        run: |
          pip install -U "yt-dlp[default]" requests Pillow numpy "opencv-python-headless==4.11.0.86" scenedetect-headless google-auth google-api-python-client faster-whisper
          sudo apt-get update
          sudo apt-get install -y --fix-missing ffmpeg

      - name: Descarregar fonts
        run: |
          mkdir -p ~/fonts
          # si GitHub falla un moment, ho torna a provar en comptes d'aturar-ho tot
          baixa() { curl -fsSL --retry 8 --retry-delay 5 --retry-all-errors "$1" -o "$2"; }
          baixa "https://raw.githubusercontent.com/JulietaUla/Montserrat/master/fonts/ttf/Montserrat-SemiBold.ttf" ~/fonts/Montserrat-SemiBold.ttf
          for f in Bold SemiBold ExtraBoldItalic; do
            baixa "https://raw.githubusercontent.com/google/fonts/main/ofl/barlowcondensed/BarlowCondensed-$f.ttf" ~/fonts/BarlowCondensed-$f.ttf
          done

      - name: Descarregar cookies des del Drive
        env:
          GDRIVE_FILE_ID: ${{ secrets.GDRIVE_FILE_ID }}
        run: |
          python3 << 'PYEOF'
          import os
          import requests
          from google.oauth2.service_account import Credentials
          from googleapiclient.discovery import build

          r = requests.get(
              "https://drive.google.com/uc?export=download&id=" + os.environ["GDRIVE_FILE_ID"],
              timeout=60
          )
          r.raise_for_status()

          with open("credentials.json", "wb") as f:
              f.write(r.content)

          creds = Credentials.from_service_account_file(
              "credentials.json",
              scopes=["https://www.googleapis.com/auth/drive"]
          )
          service = build("drive", "v3", credentials=creds)
          files = service.files().list(
              q="name='cookies.txt'",
              fields="files(id, name)"
          ).execute().get("files", [])

          if not files:
              raise SystemExit("No s'ha trobat cookies.txt al Drive")

          with open("cookies.txt", "wb") as f:
              f.write(service.files().get_media(fileId=files[0]["id"]).execute())

          print("Cookies OK")
          PYEOF

      - name: Recuperar els clips ja baixats
        uses: actions/cache/restore@v4
        with:
          path: ~/clips_guardats
          key: clips-${{ github.event.inputs.projecte }}-${{ github.run_id }}
          restore-keys: |
            clips-${{ github.event.inputs.projecte }}-

      - name: Muntar el video
        env:
          PROJECTE: ${{ github.event.inputs.projecte }}
          PROJECTE_JSON: ${{ github.event.inputs.projecte_json }}
          NARRADOR: ${{ github.event.inputs.narrador }}
          GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
        run: |
          rm -rf ~/output
          fallat=0
          if [ "$NARRADOR" != "nomes amb narrador" ]; then
            python3 -u odov_studio.py || fallat=1
          fi
          # la versio amb narrador es un altre projecte: studio_<nom>_narrador.json
          if [ "$NARRADOR" != "nomes sense narrador" ]; then
            net=$(echo "$PROJECTE" | tr 'A-Z' 'a-z' | sed 's/^studio_//; s/\.json$//; s/_narrador$//; s/ //g')
            if [ -f "studio_${net}_narrador.json" ]; then
              PROJECTE="${net}_narrador" PROJECTE_JSON="" python3 -u odov_studio.py || fallat=1
            else
              echo "::warning::no hi ha studio_${net}_narrador.json: no es fa la versio amb narrador"
            fi
          fi
          exit $fallat

      - name: Guardar els clips bons per a la propera
        if: always()
        continue-on-error: true
        uses: actions/cache/save@v4
        with:
          path: ~/clips_guardats
          key: clips-${{ github.event.inputs.projecte }}-${{ github.run_id }}

      - name: Pujar a GitHub Releases
        if: always()
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
          REPO: ${{ github.repository }}
        run: |
          python3 << 'PYEOF'
          import glob
          import os
          import requests

          tag = "studio_generat"
          api = "https://api.github.com/repos/" + os.environ["REPO"] + "/releases"
          headers = {
              "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
              "Accept": "application/vnd.github+json"
          }

          r = requests.get(api + "/tags/" + tag, headers=headers, timeout=60)

          if r.status_code == 404:
              r = requests.post(
                  api,
                  headers=headers,
                  json={"tag_name": tag, "name": "ODOV Studio"},
                  timeout=60
              )

          r.raise_for_status()
          release = r.json()
          upload_url = release["upload_url"].split("{")[0]

          for nom, tipus in (("studio_final.mp4", "video/mp4"), ("studio_final_narrador.mp4", "video/mp4"),
                             ("studio_veus.mp3", "audio/mpeg"), ("studio_descripcio.txt", "text/plain"),
                             ("studio_estat.json", "application/json"), ("studio_estat_narrador.json", "application/json"),
                             *((os.path.basename(v), "audio/wav") for v in glob.glob(os.path.expanduser("~/output/veu_*.wav")))):
              # nomes se substitueix el que s'ha fet de nou en aquesta execucio
              if not os.path.exists(os.path.expanduser("~/output/" + nom)):
                  continue

              for asset in release.get("assets", []):
                  if asset["name"] == nom:
                      requests.delete(asset["url"], headers=headers, timeout=60).raise_for_status()

              with open(os.path.expanduser("~/output/" + nom), "rb") as f:
                  r = requests.post(
                      upload_url + "?name=" + nom,
                      headers={**headers, "Content-Type": tipus},
                      data=f,
                      timeout=900
                  )

              r.raise_for_status()
              print("Pujat:", nom)

          base = "https://github.com/" + os.environ["REPO"] + "/releases/download/" + tag + "/"
          with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
              for nom, titol in (("studio_final.mp4", "Video sense narrador"), ("studio_final_narrador.mp4", "Video amb narrador"),
                                 ("studio_veus.mp3", "Mostra de veus")):
                  if os.path.exists(os.path.expanduser("~/output/" + nom)):
                      print(base + nom)
                      f.write("### [" + titol + "](" + base + nom + ")\n")
          PYEOF
