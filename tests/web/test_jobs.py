"""Análisis completos, con descarga y motor simulados. Las sesiones duran 5
minutos: con precisión normal son 10 fragmentos, uno cada 30 segundos."""

import asyncio
from contextlib import asynccontextmanager

import pytest

from src.core.models import Match
from src.core.sampling import SPEEDS, Precision, max_requests
from src.engines.base import EngineAuthError, EngineRateLimited, EngineUnavailable
from src.library.olaf import IndexFailure
from src.sources.errors import SourceError
from src.web.database import Database
from src.web.errors import ApiError
from src.web.jobs import JobManager, _Tally
from src.web.library import Library
from src.web.library_files import LibraryFiles
from src.web.settings import Settings
from src.web.store import JobStatus, Store
from tests.web.fakes import WEAK_SCORE, FakeEngine, FakeIndex, FakeSource, add_library_song, make_info, song

NORMAL = Precision.NORMAL
ALL_STATUSES = [JobStatus.QUEUED, JobStatus.DOWNLOADING, JobStatus.RECOGNIZING, JobStatus.COMPLETED]


@pytest.fixture(autouse=True)
def fast_clips_except_once(request):
    """Solo corta el audio de verdad el análisis completo."""
    if request.node.name != "test_complete_analysis":
        request.getfixturevalue("fast_clips")


class Bench:
    """Todo lo necesario para analizar, con atajos para los tests."""

    def __init__(self, folder, audio):
        self.temp_dir = folder / "tmp"
        self.database = Database(folder / "db.sqlite3")
        self.store = Store(self.database)
        self.source = FakeSource(audio)
        self.engine = FakeEngine()
        self.index = FakeIndex()
        self.library = Library(LibraryFiles(self.database), self.index, Settings(data_dir=folder, music_dir="/Musica"))
        self.create_manager()

    def create_manager(self):
        engines = {"shazam": self.engine, "audd": self.engine}
        self.jobs = JobManager(self.store, self.source, engines, self.library, self.temp_dir)

    def own(self, title, *played, version=""):
        """Canción de la biblioteca que suena en estos segundos de la sesión, desde el principio y poco claros."""
        path = f"Sello/{title}.mp3"
        add_library_song(LibraryFiles(self.database), self.index, path, f"Artista {title}", f"{title} {version}".strip())
        for position in played:
            self.index.sounds.setdefault((position, 1.0), []).append(
                (f"{title}.mp3", WEAK_SCORE, position - played[0]))

    def add_set(self, external_id="1", **changes):
        return self.store.add_set(make_info(external_id, **changes)).id

    async def finish(self, job):
        """Espera a que termine y devuelve su estado final."""
        async with asyncio.timeout(10):
            return [snapshot.job async for snapshot in self.jobs.follow(job.id)][-1]

    async def analyze(self, set_id, **options):
        return await self.finish(self.jobs.enqueue(set_id, "shazam", NORMAL, **options))

    def tracks(self, set_id):
        return "".join(row["title"] or "-" for row in self.store.list_entries(set_id))

    def temp_files(self):
        return list(self.temp_dir.rglob("*"))

    def edit_something(self, set_id):
        with self.database.transaction() as connection:
            connection.execute("UPDATE entries SET edited = 1 WHERE set_id = ?", (set_id,))


@pytest.fixture
def run(tmp_path, audio):
    """Ejecuta un test asíncrono con el gestor en marcha."""

    @asynccontextmanager
    async def started():
        bench = Bench(tmp_path, audio)
        bench.jobs.start()
        try:
            yield bench
        finally:
            await bench.jobs.stop()
            bench.database.close()

    def execute(test):
        async def body():
            async with started() as bench:
                await test(bench)
        asyncio.run(body())
    return execute


# --- Análisis completo --------------------------------------------------------------------

def test_complete_analysis(run):
    async def test(bench):
        names = "AAA-BBBCCC"
        bench.engine.answer = lambda index: None if names[index] == "-" else song(names[index])
        set_id = bench.add_set()
        job = bench.jobs.enqueue(set_id, "shazam", NORMAL)
        snapshots = [snapshot async for snapshot in bench.jobs.follow(job.id)]

        statuses = [snapshot.job.status for snapshot in snapshots]
        assert list(dict.fromkeys(statuses)) == ALL_STATUSES
        done = [snapshot.job.clips_done for snapshot in snapshots]
        assert done == sorted(done)
        final = snapshots[-1].job
        assert (final.clips_done, final.clips_total) == (10, 10)
        assert max(snapshot.live.tracks_found for snapshot in snapshots) == 3

        assert bench.tracks(set_id) == "ABC"
        assert bench.store.get_set(set_id).active_job_id == job.id
        first = bench.store.list_entries(set_id)[0]
        assert (first["artist"], first["detections"], first["confidence"]) == ("Artista A", 3, "sure")
        assert bench.temp_files() == []
    run(test)


def test_second_pass_fills_the_gap(run):
    async def test(bench):
        # Fragmentos 3 a 6 sin reconocer: 5 puntos medios, y el motor reconoce el tercero
        names = "AAA----CCC" + "--B--"
        bench.engine.answer = lambda index: None if names[index] == "-" else song(names[index])
        set_id = bench.add_set()
        job = await bench.analyze(set_id)
        assert (job.clips_done, job.clips_total) == (15, 15)
        assert bench.engine.requests == 15
        assert bench.tracks(set_id) == "ABC"
    run(test)


def test_nothing_recognized_is_not_a_failure(run):
    async def test(bench):
        bench.engine.answer = lambda index: None
        set_id = bench.add_set()
        assert (await bench.analyze(set_id)).status is JobStatus.COMPLETED
        assert bench.tracks(set_id) == "-"
    run(test)


# --- Velocidades ------------------------------------------------------------------------------

def play(bench, songs):
    """Motor gratuito que reconoce cada fragmento a una sola velocidad: {posición: (velocidad, canción)}.

    Devuelve la lista de lo que se le pregunta.
    """
    asked = []

    async def recognize(clip, on_wait=None):
        position, speed = clip.read_text().split()
        asked.append((int(position), float(speed)))
        right_speed, match = songs.get(int(position), (None, None))
        return match if float(speed) == right_speed else None

    bench.engine.recognize = recognize
    bench.engine.is_paid = False
    return asked


def test_sped_up_songs(run):
    async def test(bench):
        a, b = song("A"), song("B")
        asked = play(bench, {**{30 * i: (0.88, a) for i in range(5)}, **{30 * i: (1.0, b) for i in range(5, 10)}})
        set_id = bench.add_set()
        job = bench.jobs.enqueue(set_id, "shazam", NORMAL)
        snapshots = [snapshot async for snapshot in bench.jobs.follow(job.id)]
        # La recuerda cuando se repite la misma canción, y vuelve a buscarla al cambiar de tema
        assert asked == [(0, 1), (0, 0.94), (0, 0.88), (30, 1), (30, 0.94), (30, 0.88), (60, 0.88), (90, 0.88),
                         (120, 0.88), (150, 0.88), (150, 1), (180, 0.88), (180, 1), (210, 1), (240, 1), (270, 1)]
        entries = bench.store.list_entries(set_id)
        assert [(entry["title"], entry["position"], entry["detections"]) for entry in entries] == [
            ("A", 0, 5), ("B", 150, 5)]
        assert 1.6 in [snapshot.live.requests_per_clip for snapshot in snapshots]
    run(test)


def test_a_single_wrong_song_does_not_change_the_speed(run):
    async def test(bench):
        songs = {30 * i: (1.0, song("A")) for i in range(10)}
        songs[120] = (0.88, song("X"))
        asked = play(bench, songs)
        set_id = bench.add_set()
        await bench.analyze(set_id)
        assert [speed for position, speed in asked if position > 120] == [1] * 5
        assert bench.tracks(set_id) == "A"
    run(test)


def test_nothing_recognized_at_any_speed(run):
    async def test(bench):
        asked = play(bench, {})
        set_id = bench.add_set()
        assert (await bench.analyze(set_id)).status is JobStatus.COMPLETED
        assert len(asked) == 10 * 3 + 9       # la segunda pasada prueba una sola velocidad
        assert len(asked) <= max_requests(300, NORMAL, speeds=len(SPEEDS))
        assert bench.tracks(set_id) == "-"
    run(test)


def test_second_pass_uses_the_last_speed_that_worked(run):
    async def test(bench):
        a, b = song("A"), song("B")
        asked = play(bench, {0: (0.94, a), 30: (0.94, a), 135: (0.94, b), 240: (0.94, a), 270: (0.94, a)})
        set_id = bench.add_set()
        await bench.analyze(set_id)
        second_pass = [request for request in asked if request[0] % 30]
        assert second_pass and {speed for _, speed in second_pass} == {0.94}
        found = next(entry for entry in bench.store.list_entries(set_id) if entry["title"] == "B")
        assert (found["position"], found["confidence"]) == (135, "doubtful")
    run(test)


def test_sets_of_other_djs_are_not_songs(run):
    async def test(bench):
        other = Match(artist="B-GORMOR", title="B-GORMOR SET VULKAN X MR", track_id="9")
        songs = {30 * i: (0.94, song("A")) for i in range(10)}
        asked = play(bench, songs)
        right = bench.engine.recognize

        async def recognize(clip, on_wait=None):
            return await right(clip) or other
        bench.engine.recognize = recognize
        set_id = bench.add_set()
        await bench.analyze(set_id)
        assert bench.tracks(set_id) == "A"
        assert len(asked) == 12
    run(test)


def test_paid_engines_ask_once_for_each_clip(run):
    async def test(bench):
        asked = play(bench, {30 * i: (0.94, song("A")) for i in range(10)})
        bench.engine.is_paid = True
        await bench.analyze(bench.add_set())
        assert {speed for _, speed in asked} == {1}
        assert len(asked) == 10 + 9
    run(test)


# --- Tracklist del autor -----------------------------------------------------------------------

LISTING = "Artista A - A\nOtro - Falta\nArtista C - C"


def with_gap(index):
    return song("A") if index < 3 else song("C") if index in (8, 9) else None


def test_the_published_tracklist_completes_the_result(run):
    async def test(bench):
        bench.engine.answer = with_gap
        set_id = bench.add_set(description=LISTING)
        await bench.analyze(set_id)
        assert [(row["title"], row["list_status"]) for row in bench.store.list_entries(set_id)] == [
            ("A", "listed"), ("Falta", "proposed_nearby"), ("C", "listed")]
    run(test)


def test_old_sets_ask_for_their_description(run):
    async def test(bench):
        bench.engine.answer = with_gap
        info = make_info(description=LISTING)
        bench.source.infos[info.url] = info
        set_id = bench.add_set(description=None)
        await bench.analyze(set_id)
        assert "Falta" in bench.tracks(set_id)
        assert bench.store.get_set(set_id).info.description == LISTING
    run(test)


def test_the_analysis_goes_on_without_the_description(run):
    async def test(bench):
        bench.source.info_error = SourceError("unreachable", "No responde")
        set_id = bench.add_set(description=None)
        assert (await bench.analyze(set_id)).status is JobStatus.COMPLETED
        assert bench.tracks(set_id) == "A"
        assert bench.store.get_set(set_id).info.description is None     # se intentará la próxima vez
    run(test)


# --- Biblioteca del usuario ------------------------------------------------------------------------

def test_the_engine_is_only_asked_for_what_is_not_in_the_library(run):
    async def test(bench):
        bench.own("L", 60, 90, 150, version="(Extended Mix)")       # el fragmento de 120 no se reconoce
        set_id = bench.add_set()
        job = await bench.analyze(set_id)
        assert (job.clips_done, job.clips_total, bench.engine.requests) == (10, 10, 6)
        rows = bench.store.list_entries(set_id)
        assert [(row["title"], row["position"], row["detections"], row["library_path"]) for row in rows] == [
            ("A", 0, 2, None), ("L", 60, 4, "Sello/L.mp3"), ("A", 180, 4, None)]
        assert (rows[1]["artist"], rows[1]["version"], rows[1]["confidence"]) == ("Artista L", "Extended Mix", "sure")
    run(test)


def test_without_songs_the_library_is_not_searched(run):
    async def test(bench):
        assert (await bench.analyze(bench.add_set())).status is JobStatus.COMPLETED
        assert (bench.index.searches, bench.engine.requests) == (0, 10)
    run(test)


def test_silence_is_neither_searched_nor_asked_about(run, monkeypatch):
    for module in ("src.web.jobs", "src.web.library_search"):
        monkeypatch.setattr(f"{module}.has_sound", lambda clip: int(clip.read_text().split()[0]) < 180)

    async def test(bench):
        bench.own("L", 180, 210, 240, 270)      # tiene un silencio que se parece al del final de la sesión
        set_id = bench.add_set()
        job = await bench.analyze(set_id)
        # 10 fragmentos y 4 intermedios, y suenan los de 0 a 150 segundos y el de 165
        assert (job.status, job.clips_done, bench.engine.requests) == (JobStatus.COMPLETED, 14, 7)
        assert bench.tracks(set_id) == "A-"
    run(test)


def test_the_second_pass_confirms_a_doubtful_clip(run):
    async def test(bench):
        bench.engine.answer = lambda index: None
        bench.own("L", 90, 105)
        set_id = bench.add_set()
        job = await bench.analyze(set_id)
        assert bench.tracks(set_id) == "-L-"
        assert [row["position"] for row in bench.store.list_entries(set_id)][1] == 90
        # 10 fragmentos y 9 intermedios, y por el de 105 ya no se pregunta
        assert (job.clips_done, bench.engine.requests) == (19, 10 + 8)
    run(test)


def test_the_library_corrects_the_engine_when_retrying(run):
    async def test(bench):
        bench.engine.answer = fail_at(5, 6, error=EngineUnavailable)
        set_id = bench.add_set()
        failed = await bench.analyze(set_id)
        assert (failed.status, failed.clips_done) == (JobStatus.FAILED, 7)
        bench.own("L", 0, 60, 120, 180)
        bench.engine.answer = lambda index: song("A")
        before = bench.engine.requests
        assert (await bench.finish(bench.jobs.retry(failed.id))).status is JobStatus.COMPLETED
        # De los 0 a los 180 segundos es la de la biblioteca, aunque el motor dijo otra en los cinco primeros
        assert bench.tracks(set_id) == "LA"
        assert bench.engine.requests - before == 3
    run(test)


@pytest.mark.parametrize("error", [IndexFailure("MDB_INVALID"), RuntimeError("inesperado")])
def test_the_analysis_goes_on_if_the_library_fails(run, error):
    async def test(bench):
        bench.own("L", 0, 60)
        bench.index.error = error
        set_id = bench.add_set()
        assert (await bench.analyze(set_id)).status is JobStatus.COMPLETED
        assert (bench.tracks(set_id), bench.engine.requests) == ("A", 10)
    run(test)


def test_cancel_during_the_library_search(run):
    async def test(bench):
        bench.own("L", 0, 60)
        bench.index.pause_at = "search"
        job = bench.jobs.enqueue(bench.add_set(), "shazam", NORMAL)
        await asyncio.wait_for(bench.index.paused.wait(), 10)
        snapshot = bench.jobs.snapshot(job.id)
        assert (snapshot.job.status, snapshot.live.library_percent) == (JobStatus.RECOGNIZING, 0)
        assert (await bench.jobs.cancel(job.id)).status is JobStatus.CANCELLED
        assert bench.engine.requests == 0 and bench.temp_files() == []
    run(test)


def test_library_progress(run):
    async def test(bench):
        bench.own("L", 0, 60)
        bench.index.pause_at = "search"
        job = bench.jobs.enqueue(bench.add_set(duration=300), "shazam", Precision.THOROUGH)     # 20 fragmentos
        await asyncio.wait_for(bench.index.paused.wait(), 10)
        shown = []
        async for snapshot in bench.jobs.follow(job.id):
            shown.append(snapshot.live.library_percent)
            bench.index.gate.set()
        assert shown[0] == 0 and 80 in shown and shown[-1] is None      # de 16 en 16 fragmentos
    run(test)


# --- Fallos -----------------------------------------------------------------------------------

def test_download_failure(run):
    async def test(bench):
        bench.source.error = SourceError("private", "La sesión es privada")
        job = await bench.analyze(bench.add_set())
        assert (job.status, job.error_code, job.error_message) == (JobStatus.FAILED, "private", "La sesión es privada")
        assert bench.engine.requests == 0
        assert bench.temp_files() == []
    run(test)


def test_incomplete_audio(run):
    async def test(bench):
        job = await bench.analyze(bench.add_set(duration=5400))
        assert (job.status, job.error_code) == (JobStatus.FAILED, "incomplete_audio")
        assert bench.engine.requests == 0
    run(test)


def fail_at(*indexes, error=EngineUnavailable):
    def answer(index):
        if index in indexes:
            raise error("fallo")
        return song("A")
    return answer


def test_a_few_failed_clips_are_tolerated(run):
    async def test(bench):
        bench.engine.answer = fail_at(4)      # 1 de 10: justo el 10 %
        set_id = bench.add_set()
        assert (await bench.analyze(set_id)).status is JobStatus.COMPLETED
        assert bench.tracks(set_id) == "A"
    run(test)


def test_too_many_failed_clips(run):
    async def test(bench):
        bench.engine.answer = fail_at(4, 6)
        job = await bench.analyze(bench.add_set())
        assert (job.status, job.error_code) == (JobStatus.FAILED, "engine_unavailable")
        assert bench.engine.requests == 7     # no sigue preguntando
        assert bench.temp_files() == []
    run(test)


def test_failures_of_both_passes_are_added(run):
    async def test(bench):
        # La primera pasada tiene un fallo de 10 y la segunda, uno de 9: 2 de 19 supera el 10 %
        def answer(index):
            if index in (4, 12):
                raise EngineUnavailable("fallo")
        bench.engine.answer = answer
        job = await bench.analyze(bench.add_set())
        assert (job.status, job.clips_total) == (JobStatus.FAILED, 19)
    run(test)


@pytest.mark.parametrize("answered, failed, hopeless", [
    (0, 2, False), (0, 3, True),            # caído: no ha respondido a ninguno
    (1, 3, False), (200, 24, False), (200, 25, True),
])
def test_when_to_give_up_in_a_two_hour_set(answered, failed, hopeless):
    assert _Tally(answered, failed).is_hopeless(total=240) is hopeless


@pytest.mark.parametrize("error, code", [(EngineAuthError, "engine_auth"), (EngineRateLimited, "engine_limited")])
def test_errors_that_stop_at_once(run, error, code):
    async def test(bench):
        bench.engine.answer = fail_at(2, error=error)
        job = await bench.analyze(bench.add_set())
        assert (job.status, job.error_code) == (JobStatus.FAILED, code)
        assert bench.engine.requests == 3
        assert job.clips_done == 2            # se conserva lo reconocido
    run(test)


def test_unexpected_error_does_not_stop_the_queue(run):
    async def test(bench):
        bench.source.error = RuntimeError("detalle interno")
        failed = await bench.analyze(bench.add_set("1"))
        assert (failed.status, failed.error_code) == (JobStatus.FAILED, "internal_error")
        assert "detalle" not in failed.error_message
        bench.source.error = None
        assert (await bench.analyze(bench.add_set("2"))).status is JobStatus.COMPLETED
    run(test)


# --- Lo encontrado por un análisis sin terminar ------------------------------------------------------

def limited_after(names):
    """Motor que responde con estas canciones y después limita las peticiones."""
    pending = iter(names)

    def answer(index):
        name = next(pending, None)
        if name is None:
            raise EngineRateLimited("Demasiadas peticiones")
        return song(name)
    return answer


def stretches(bench, set_id):
    return [(row["title"] or "-", row["position"], bool(row["analyzed"])) for row in bench.store.list_entries(set_id)]


@pytest.mark.parametrize("how", ["fail", "cancel", "restart"])
def test_a_stopped_analysis_keeps_what_it_found(run, how):
    async def test(bench):
        bench.engine.answer = limited_after("AABB")
        if how != "fail":
            bench.engine.pause_at = 4
        set_id = bench.add_set()
        job = bench.jobs.enqueue(set_id, "shazam", NORMAL)
        if how == "fail":
            await bench.finish(job)
        else:
            await asyncio.wait_for(bench.engine.paused.wait(), 10)
        if how == "cancel":
            await bench.jobs.cancel(job.id)
        if how == "restart":
            await bench.jobs.stop()
            bench.create_manager()
            bench.jobs.start()

        stopped = bench.store.get_job(job.id)
        assert stopped.status is (JobStatus.CANCELLED if how == "cancel" else JobStatus.FAILED)
        assert stopped.percent == 40
        assert stretches(bench, set_id) == [("A", 0, True), ("B", 60, True), ("-", 120, False)]
        assert bench.store.get_set(set_id).active_job_id == job.id
    run(test)


def test_songs_appear_while_the_analysis_goes_on(run):
    async def test(bench):
        bench.own("L", 210, 240)
        bench.engine.answer = lambda index: song("AAB"[min(index, 2)])
        bench.engine.pause_at = 3
        set_id = bench.add_set()
        job = bench.jobs.enqueue(set_id, "shazam", NORMAL)
        await asyncio.wait_for(bench.engine.paused.wait(), 10)
        assert bench.store.get_job(job.id).status is JobStatus.RECOGNIZING
        # Las de la biblioteca se saben desde el principio, aunque suenen después
        assert stretches(bench, set_id) == [("A", 0, True), ("B", 60, True), ("-", 90, False), ("L", 210, True)]
        assert bench.jobs.snapshot(job.id).live.tracks_found == 3
        bench.engine.gate.set()
        assert (await bench.finish(job)).percent == 100
        assert bench.tracks(set_id) == "ABLB"
    run(test)


def test_a_stretch_stops_being_unanalyzed_even_if_it_does_not_change(run):
    async def test(bench):
        bench.own("L", *range(90, 300, 30))
        bench.engine.answer = lambda index: None
        bench.engine.pause_at = 1
        set_id = bench.add_set()
        bench.jobs.enqueue(set_id, "shazam", NORMAL)
        await asyncio.wait_for(bench.engine.paused.wait(), 10)
        assert stretches(bench, set_id) == [("-", 0, True), ("L", 90, True)]
    run(test)


def test_without_any_answer_there_is_no_tracklist(run):
    async def test(bench):
        bench.engine.answer = limited_after("")
        set_id = bench.add_set(description="00:00 Artista A - A\n01:00 Otro - B\n02:00 Otro - C")
        job = await bench.analyze(set_id)
        assert (job.status, job.percent) == (JobStatus.FAILED, 0)
        assert bench.store.list_entries(set_id) == []
        assert bench.store.get_set(set_id).active_job_id is None
    run(test)


def test_the_published_tracklist_completes_what_is_missing(run):
    async def test(bench):
        bench.engine.answer = limited_after("AA")
        set_id = bench.add_set(description="00:00 Artista A - A\n01:30 Otro - B\n03:00 Otro - C")
        job = bench.jobs.enqueue(set_id, "shazam", NORMAL)
        shown = [snapshot.live.tracks_found async for snapshot in bench.jobs.follow(job.id)]
        assert [(row["title"], row["position"], row["list_status"]) for row in bench.store.list_entries(set_id)] == [
            ("A", 0, "listed"), ("B", 90, "proposed"), ("C", 180, "proposed")]
        assert max(shown) == 1      # las propuestas no cuentan como encontradas
    run(test)


def test_continuing_completes_the_tracklist(run):
    async def test(bench):
        bench.engine.answer = limited_after("AAB")
        set_id = bench.add_set()
        stopped = await bench.analyze(set_id)
        bench.engine.answer = lambda index: song("C")
        assert (await bench.finish(bench.jobs.retry(stopped.id))).status is JobStatus.COMPLETED
        assert stretches(bench, set_id) == [("A", 0, True), ("B", 60, True), ("C", 90, True)]
    run(test)


@pytest.mark.parametrize("advances", [True, False])
def test_corrections_of_an_unfinished_tracklist(run, advances):
    async def test(bench):
        bench.engine.answer = limited_after("AAB")
        set_id = bench.add_set()
        stopped = await bench.analyze(set_id)
        bench.edit_something(set_id)
        with pytest.raises(ApiError) as error:
            bench.jobs.retry(stopped.id)
        assert error.value.code == "edits_would_be_lost"

        bench.engine.answer = limited_after("C" if advances else "")
        await bench.finish(bench.jobs.retry(stopped.id, discard_edits=True))
        # Si el reintento no aporta nada, no hay motivo para perderlas
        assert bench.store.has_edits(set_id) is not advances
    run(test)


@pytest.mark.parametrize("answered, kept", [("B", "A-"), ("BBB", "B-")])
def test_the_unfinished_tracklist_that_went_further_is_kept(run, answered, kept):
    async def test(bench):
        bench.engine.answer = limited_after("AAAA")         # 4 de 10
        set_id = bench.add_set()
        first = await bench.analyze(set_id)
        bench.engine.answer = limited_after(answered)
        second = await bench.finish(bench.jobs.enqueue(set_id, "audd", Precision.FAST))      # de 5
        assert second.status is JobStatus.FAILED
        assert bench.tracks(set_id) == kept
        assert bench.store.get_set(set_id).active_job_id == (first.id if kept == "A-" else second.id)
        # El último es el que se continúa
        bench.engine.answer = lambda index: song("C")
        assert (await bench.finish(bench.jobs.retry(second.id))).status is JobStatus.COMPLETED
        assert bench.store.latest_job(set_id).id == bench.store.get_set(set_id).active_job_id == second.id
    run(test)


# --- Cola y cancelación ---------------------------------------------------------------------------

async def start_three(bench):
    """Un análisis detenido en el tercer fragmento y dos en cola."""
    bench.engine.pause_at = 2
    jobs = [bench.jobs.enqueue(bench.add_set(name), "shazam", NORMAL) for name in ("1", "2", "3")]
    await asyncio.wait_for(bench.engine.paused.wait(), 10)
    return jobs


def test_queue_keeps_the_order(run):
    async def test(bench):
        jobs = await start_three(bench)
        assert [bench.jobs.snapshot(job.id).queue_position for job in jobs] == [None, 1, 2]
        assert bench.jobs.snapshot(jobs[0].id).live.waiting
        bench.engine.gate.set()
        for job in jobs:
            assert (await bench.finish(job)).status is JobStatus.COMPLETED
        assert bench.source.downloads == ["1", "2", "3"]
    run(test)


def test_waiting_notice_disappears_with_the_next_answer(run):
    async def test(bench):
        [job, *_] = await start_three(bench)
        bench.engine.pause_at = 3
        bench.engine.paused.clear()
        gate, bench.engine.gate = bench.engine.gate, asyncio.Event()
        bench.engine.notify_wait = False
        gate.set()
        await asyncio.wait_for(bench.engine.paused.wait(), 10)
        snapshot = bench.jobs.snapshot(job.id)
        assert snapshot.job.clips_done == 3
        assert not snapshot.live.waiting
    run(test)


def test_cancel_running_job(run):
    async def test(bench):
        jobs = await start_three(bench)
        cancelled = await asyncio.wait_for(bench.jobs.cancel(jobs[0].id), 5)
        assert cancelled.status is JobStatus.CANCELLED
        assert not (bench.temp_dir / str(jobs[0].id)).exists()
        for job in jobs[1:]:
            assert (await bench.finish(job)).status is JobStatus.COMPLETED
        assert bench.temp_files() == []
        assert bench.engine.requests == 3 + 10 + 10
    run(test)


def test_cancel_during_the_download(run):
    async def test(bench):
        bench.source.gate = asyncio.Event()
        job = bench.jobs.enqueue(bench.add_set(), "shazam", NORMAL)
        async for snapshot in bench.jobs.follow(job.id):
            if snapshot.live.download_percent == 50:
                break
        assert (await bench.jobs.cancel(job.id)).status is JobStatus.CANCELLED
        assert bench.temp_files() == []
        assert bench.engine.requests == 0
    run(test)


def test_cancel_queued_job(run):
    async def test(bench):
        jobs = await start_three(bench)
        assert (await bench.jobs.cancel(jobs[1].id)).status is JobStatus.CANCELLED
        assert bench.jobs.snapshot(jobs[2].id).queue_position == 1
        bench.engine.gate.set()
        await bench.finish(jobs[2])
        assert bench.source.downloads == ["1", "3"]
    run(test)


def test_cancel_right_after_sending(run):
    async def test(bench):
        job = bench.jobs.enqueue(bench.add_set(), "shazam", NORMAL)
        await asyncio.sleep(0)
        assert (await bench.jobs.cancel(job.id)).status is JobStatus.CANCELLED
        assert (await bench.analyze(bench.add_set("2"))).status is JobStatus.COMPLETED
        assert bench.source.downloads[-1] == "2"
    run(test)


def test_cannot_cancel_a_finished_job(run):
    async def test(bench):
        job = await bench.analyze(bench.add_set())
        with pytest.raises(ApiError) as error:
            await bench.jobs.cancel(job.id)
        assert error.value.status == 409
        assert bench.store.get_job(job.id) == job
        with pytest.raises(ApiError) as error:
            await bench.jobs.cancel(999)
        assert error.value.status == 404
    run(test)


# --- Reintentar y volver a analizar -------------------------------------------------------------------

def test_retry_only_asks_for_what_is_missing(run):
    async def test(bench):
        bench.engine.answer = fail_at(2, 6, error=EngineUnavailable)
        set_id = bench.add_set()
        failed = await bench.analyze(set_id)
        assert failed.status is JobStatus.FAILED
        before = bench.engine.requests        # 7: cinco respuestas y dos fallos
        bench.engine.answer = lambda index: song("A")

        queued = bench.jobs.retry(failed.id)
        assert queued.clips_done == 5         # los fallidos ya no cuentan
        finished = await bench.finish(queued)
        assert (finished.id, finished.status, finished.error_code) == (failed.id, JobStatus.COMPLETED, None)
        assert bench.engine.requests - before == 5
        assert bench.source.downloads == ["1", "1"]
        assert bench.store.list_entries(set_id)[0]["detections"] == 10
    run(test)


def test_retry_after_cancelling(run):
    async def test(bench):
        jobs = await start_three(bench)
        await bench.jobs.cancel(jobs[0].id)
        bench.jobs.retry(jobs[0].id)
        assert (await bench.finish(jobs[0])).status is JobStatus.COMPLETED
        # Pasa al final de la cola
        assert bench.source.downloads == ["1", "2", "3", "1"]
    run(test)


def test_retry_a_completed_job(run):
    async def test(bench):
        job = await bench.analyze(bench.add_set())
        with pytest.raises(ApiError) as error:
            bench.jobs.retry(job.id)
        assert error.value.code == "job_completed"
    run(test)


def test_a_completed_job_cannot_be_stopped(run):
    async def test(bench):
        job = await bench.analyze(bench.add_set())
        bench.store.stop_job(job.id, JobStatus.CANCELLED)
        assert bench.store.get_job(job.id) == job
    run(test)


def test_one_job_at_a_time_for_each_set(run):
    async def test(bench):
        jobs = await start_three(bench)
        for job in jobs[:2]:
            with pytest.raises(ApiError) as error:
                bench.jobs.enqueue(job.set_id, "audd", NORMAL)
            assert error.value.code == "set_busy"
    run(test)


def test_new_analysis_replaces_the_tracklist(run):
    async def test(bench):
        set_id = bench.add_set()
        await bench.analyze(set_id)
        bench.engine.answer = lambda index: song("B")
        job = bench.jobs.enqueue(set_id, "audd", Precision.FAST)
        assert (await bench.finish(job)).clips_total == 5
        assert bench.tracks(set_id) == "B"
        assert bench.store.get_set(set_id).active_job_id == job.id
    run(test)


@pytest.mark.parametrize("how", ["fail", "cancel"])
def test_unfinished_new_analysis_keeps_the_tracklist(run, how):
    async def test(bench):
        set_id = bench.add_set()
        first = await bench.analyze(set_id)
        bench.engine.answer = fail_at(*range(100)) if how == "fail" else lambda index: song("B")
        if how == "cancel":
            bench.engine.pause_at = 12
        job = bench.jobs.enqueue(set_id, "audd", NORMAL)
        if how == "cancel":
            await asyncio.wait_for(bench.engine.paused.wait(), 10)
            await bench.jobs.cancel(job.id)
        assert (await bench.finish(job)).status in (JobStatus.FAILED, JobStatus.CANCELLED)
        assert bench.tracks(set_id) == "A"
        assert bench.store.get_set(set_id).active_job_id == first.id
    run(test)


def test_edits_need_confirmation(run):
    async def test(bench):
        set_id = bench.add_set()
        await bench.analyze(set_id)
        bench.edit_something(set_id)
        with pytest.raises(ApiError) as error:
            bench.jobs.enqueue(set_id, "shazam", NORMAL)
        assert (error.value.status, error.value.code) == (409, "edits_would_be_lost")
        assert (await bench.analyze(set_id, discard_edits=True)).status is JobStatus.COMPLETED
        assert not bench.store.has_edits(set_id)
    run(test)


# --- Reinicio --------------------------------------------------------------------------------------------

def test_restart_with_pending_work(run):
    async def test(bench):
        jobs = await start_three(bench)
        await bench.jobs.stop()
        leftover = bench.temp_dir / "99" / "audio.m4a.part"
        leftover.parent.mkdir(parents=True)
        leftover.write_bytes(b"resto")

        bench.engine.pause_at = None
        bench.create_manager()
        bench.jobs.start()
        assert not leftover.exists()
        interrupted = bench.store.get_job(jobs[0].id)
        assert (interrupted.status, interrupted.error_code) == (JobStatus.FAILED, "interrupted")
        for job in jobs[1:]:
            assert (await bench.finish(job)).status is JobStatus.COMPLETED
        assert bench.source.downloads == ["1", "2", "3"]

        assert (await bench.finish(bench.jobs.retry(jobs[0].id))).status is JobStatus.COMPLETED
        assert bench.engine.requests == 3 + 10 + 10 + 8
    run(test)
