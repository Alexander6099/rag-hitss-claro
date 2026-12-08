# Asistente técnico documental · Gemma B

Consulta dos procedimientos públicos de Claro con Gemma 3 12B Instruct, revisa la página citada y conserva una traza de cada ejecución. El motor combina LSA, BM25 y fusión RRF. El formulario inicia con dos PDF preindexados y permite incorporar otros documentos con texto.

## Ejecutar en Windows

1. En GitHub elige **Code → Download ZIP** y extrae todo. Abre la carpeta **entrega-final** (contiene motor, pilotos y banco). Escribe **powershell** en la barra de direcciones del Explorador y pulsa Enter.
2. Necesitas [Python 3.9 o posterior para Windows](https://www.python.org/downloads/windows/), [llama.cpp para Windows](https://github.com/ggml-org/llama.cpp/releases) y [Gemma 3 12B Instruct Q3_K_M](https://huggingface.co/unsloth/gemma-3-12b-it-GGUF/blob/main/gemma-3-12b-it-Q3_K_M.gguf). Extrae el servidor y sus DLL juntos en `C:\motor` y coloca el GGUF en `C:\modelos`. Si ya ejecutaste el piloto, reutiliza ambos. Comprueba que `py -3 --version` muestre la versión instalada.
3. En la primera ventana, inicia el servidor. Si usas otro disco, ajusta las dos rutas.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File ".\pilotos\01_servidor.ps1" -Nombre gemma -Motor "C:\motor\llama-server.exe" -CarpetaModelos "C:\modelos"
```

4. Espera a que el servidor escuche en **127.0.0.1:8089**. Déjalo abierto. Abre otro PowerShell desde la misma carpeta **entrega-final** y ejecuta:

```powershell
py -3 .\motor\web_gemma.py
```

5. Abre **http://127.0.0.1:8090**. Pregunta **¿Qué tramo se sustituye si se corta el cable DROP?** y abre la fuente citada. El registro queda en `motor/resultados_web/cus01.jsonl`. Para cerrar, pulsa Ctrl+C en ambas ventanas.

Si aparece «alias solicitado», cierra el servidor de otro modelo y repite el paso 3. Si la conexión es rechazada, revisa que el primer servidor haya terminado de cargar. Si aparece «Archivo modificado», vuelve a extraer el ZIP de GitHub: el motor comprueba las huellas de los datos y del evaluador.

## Agregar un PDF (CUS02)

En el mismo Python que ejecuta la interfaz, instala una vez el lector: `py -3 -m pip install pypdf==6.21.4`. En **Documentos del corpus → Agregar documento**, selecciona un PDF con texto de hasta 20 MiB y pulsa **Agregar PDF**. La pantalla confirma las páginas y los fragmentos incorporados. Formula una pregunta específica del archivo y abre la cita para contrastarla. El índice interactivo utiliza la proyección LSA original y actualiza las estadísticas BM25 con los nuevos fragmentos. Los archivos incorporados se conservan en `motor/documentos_locales` y se restauran al iniciar. La evaluación original sigue usando el corpus fijo.

## Evidencia y evolución

- [Consulta real y captura del primer formulario local](entrega-final/evidencia-cus01/). Gemma B respondió en 9,993 s y citó la página 39. El diseño actual reorganiza esa información y destaca la cita.
- [Banco de 50 preguntas](entrega-final/banco/) y [trazas de las nueve configuraciones](entrega-final/resultados/).
- [Interfaz exploratoria de noviembre](historico/noviembre/interfaz-original.html), conservada como referencia de diseño para CUS01 y CUS02. La versión local permite consultar y abrir los PDF incluidos.
- [Documentación del prototipo anterior con Gemini](README-prototipo-inicial.md).
