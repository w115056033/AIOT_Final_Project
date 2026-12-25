import json
import os
import tempfile
import time
import unittest
from datetime import date, datetime, timedelta
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.conversation import turn
from app.iot.monitoring import analyze, observation, reassess, record, simulation
from app.main import app
from app.nlu import TW, parse_query
from app.orchestrator.planner import plan
from app.schemas import PlanRequest
from app.tools import cwa
from scripts.eval_monitor import compare


class ConversationTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, TRAILGUARD_CWA="", CWA_API_KEY="", LLM_API_KEY="")
        env.start()
        self.addCleanup(env.stop)
        self.brief = {}

    def say(self, text):
        response = turn(text, self.brief, today=date(2026, 12, 25))
        self.brief = response["brief"]
        return response

    def yushan(self):
        self.assertEqual(self.say("下週六四個新手爬玉山")["question"]["slot"], "has_permit")
        self.assertEqual(self.say("有，排雲山莊也抽到了")["question"]["slot"], "prior_ams")
        return self.say("都沒有，每人背8公斤")

    def test_context(self):
        self.assertEqual(len(self.yushan()["result"]["candidates"]), 3)
        self.assertEqual(self.brief["party_size"], 4)
        self.assertEqual(self.brief["load_kg"], 8)
        self.assertEqual(self.brief["start_date"], "2027-01-02")
        self.assertIs(self.brief["prior_ams"], False)

    def test_colloquial_replies(self):
        out = self.say("我們3個是新手小白 12/31想去爬雪山 入園跟床位都通過了")
        self.assertEqual(out["question"]["slot"], "prior_ams")
        self.assertEqual(self.brief["party_size"], 3)
        with patch.dict(os.environ, LLM_API_KEY="test"), patch("app.conversation.complete") as model:
            for text, expected in [("沒有唷", False), ("沒有喔～", False), ("我們三個都沒有啦！", False),
                                   ("有喔", True), ("沒有啦，但隊友有", True), ("應該沒有吧", None)]:
                with self.subTest(text=text):
                    result = turn(text, self.brief)
                    self.assertIs(result["brief"]["prior_ams"], expected)
                    self.assertEqual(result["parser"], "health_local")
                    self.assertEqual(result["question"] is None, expected is not None)
            model.assert_not_called()
        self.assertEqual(turn("有呀", {"route_id":"xueshan","start_date":"2026-12-31",
                                      "fitness":"novice"})["question"]["slot"], "has_hut")

    def test_equipment_reminder(self):
        self.say("三人新手12/31爬雪山，入園和床位都申請好了")
        done = self.say("沒有唷")
        self.assertIn("裝備提醒", done["text"])
        checklist = done["result"]["checklist"]
        self.assertTrue(all(item["have"] is None and item["detail"] for item in checklist["gear"]))
        self.assertIn("冬季高山", "".join(checklist["tips"]))
        self.assertIn("睡袋", self.say("需要帶哪些裝備？")["text"])
        self.assertIn("防雨", "".join(self.say("如果午後雷雨呢")["result"]["checklist"]["tips"]))
        day = turn("明天兩個新手走七星山", {})["result"]["checklist"]
        self.assertNotIn("山屋過夜", {item["group"] for item in day["gear"]})

    def test_forecast_missing_rain(self):
        periods = [("2026-12-30T18:00:00+08:00", "2026-12-31T06:00:00+08:00"),
                   ("2026-12-31T06:00:00+08:00", "2026-12-31T18:00:00+08:00")]
        elements = []
        for name, key, value in [("平均溫度","Temperature","16"), ("風速","WindSpeed","2"),
                                 ("12小時降雨機率","ProbabilityOfPrecipitation","-"), ("天氣現象","Weather","多雲")]:
            elements.append({"ElementName":name,"Time":[{"StartTime":a,"EndTime":b,"ElementValue":[{key:value}]}
                                                        for a,b in periods]})
        location = {"LocationName":"和平區","WeatherElement":elements}
        raw = {"success":True,"records":{"Locations":[{"Location":[location]}]}}
        with patch.dict(os.environ, CWA_API_KEY="test"), patch("app.tools.cwa.urlopen") as api:
            api.return_value.__enter__.return_value.read.return_value = json.dumps(raw).encode()
            blocks = cwa._fetch_town("F-D0047-075","和平區")
        document = {"fetched_at":"2026-12-25T08:00:00+08:00","note":cwa.NOTE,"source_name":cwa.SOURCE,
                    "regions":{"xueshan":{"label":"和平區","dataset":"F-D0047-075","blocks":blocks}}}
        with patch.dict(os.environ, TRAILGUARD_CWA="1"), patch("app.tools.cwa.load_document", return_value=document):
            self.say("三人新手12/31爬雪山，入園和床位都申請好了")
            out = self.say("沒有喔")
            meta = out["result"]["meta"]
            self.assertFalse(meta["forecast"]["covered"])
            self.assertIn("晴穩情境試算", meta["weather_assumption"])
            self.assertIsNone(meta["forecast"]["periods"][0]["precip"])
            self.assertIn("降雨機率未提供", out["text"])
            self.assertIn("和平區", self.say("出發日天氣如何？")["text"])
            for block in blocks:
                block["precip"] = 0.0
            full = self.say("重算")["result"]["meta"]
            self.assertTrue(full["forecast"]["covered"])
            self.assertIn("降雨機率 0%", full["weather_summary"])
            self.assertFalse(cwa.forecast_for("xueshan","2027-01-10")["periods"])

    def test_alternatives(self):
        self.yushan()
        self.assertEqual(self.say("如果下午下雨呢")["preview"]["scenario"], "thunderstorm")
        self.assertEqual(self.brief["scenario"], "normal")
        self.assertIn("安全", self.say("比較方案")["text"])
        self.assertEqual(self.say("如果第二天早上八點才出發")["preview"]["start_overrides"], {"2":"08:00"})
        self.assertFalse(self.brief["start_overrides"])

    def test_reset_permissions(self):
        self.yushan()
        self.assertEqual(self.say("改成六個人")["question"]["slot"], "has_permit")
        self.assertEqual(self.brief["party_size"], 6)
        self.assertIsNone(self.brief["has_hut"])
        self.assertEqual(self.say("玉山改成雪山")["brief"]["route_id"], "xueshan")
        self.assertIsNone(self.say("重新開始")["brief"]["route_id"])

    def test_combined_booking(self):
        msg = "我們3個新手小白 12/31想去爬雪山，已經申請好入園跟床位了"
        with patch.dict(os.environ, LLM_API_KEY="test"), patch("app.conversation.complete") as model:
            model.return_value = '{"intent":"PLAN","party_size":3,"fitness":"novice"}'
            answer = self.say(msg)
            model.assert_called_once()
        self.assertEqual(answer["question"]["slot"], "prior_ams")
        self.assertEqual(answer["text"], answer["question"]["text"])
        self.assertIs(self.brief["has_permit"], True)
        self.assertIs(self.brief["has_hut"], True)
        self.assertEqual(self.say("改成四人")["question"]["slot"], "has_permit")
        self.assertIsNone(self.brief["has_hut"])
        self.assertEqual(self.say("床位跟入園許可都辦好了")["question"]["slot"], "prior_ams")
        self.assertEqual(self.say("床位其實還在候補")["question"]["slot"], "has_hut")
        self.assertIs(self.brief["has_permit"], True)
        self.assertIsNone(self.brief["has_hut"])
        self.assertEqual(self.say("申請好了")["question"]["slot"], "prior_ams")

    def test_booking_evidence(self):
        for msg, permit, hut in [
            ("已經申請好入園跟床位了", True, True),
            ("入園和三六九山莊的床位都申請好了", True, True),
            ("入園許可與床位都已取得", True, True),
            ("入園許可有了，但床位沒抽到", True, False),
            ("還沒申請入園，床位已訂到", False, True),
            ("沒拿到入園許可和床位", False, False),
            ("入園跟床位都還沒申請好", False, False),
            ("已申請入園及床位", None, None),
            ("入園跟床位已送件，還在等結果", None, None),
            ("申請好入園跟床位了，但還沒核准", None, None),
            ("已經申請好入園跟床位，但還在審核", None, None),
            ("已經申請好入園跟床位了，還沒收到通知", None, None),
            ("入園跟床位都辦好了嗎？", None, None),
            ("想先申請好入園跟床位", None, None),
            ("入園已核准，床位還在候補", True, None),
        ]:
            with self.subTest(msg=msg):
                data = parse_query(msg)
                self.assertIs(data["has_permit"], permit)
                self.assertIs(data["has_hut"], hut)

    def test_no_replay(self):
        self.yushan()
        before = self.brief
        self.assertTrue(self.say("為什麼有高山症病史要注意")["sources"])
        self.assertEqual(self.say("監控天氣")["intent"], "START_MONITOR")
        self.assertEqual(self.brief, before)
        self.assertIn("雨衣", self.say("需要帶哪些裝備")["text"])

    def test_critical_first(self):
        for msg in ["隊友步態不穩", "沒有頭痛但意識不清", "我在玉山休息還喘"]:
            out = turn(msg, {})
            self.assertEqual(out["result"]["status"], "NO_GO")
            self.assertIn("119", out["text"])
            self.assertIsNone(out["question"])
        for scenario in ("typhoon", "closure"):
            self.assertEqual(plan(PlanRequest(scenario=scenario))["status"], "NO_GO")
        self.assertEqual(turn("我有頭痛怎麼辦", {})["result"]["status"], "HOLD")
        self.yushan()
        self.assertEqual(self.say("我有頭痛")["result"]["status"], "HOLD")
        self.assertEqual(self.say("如果隊友步態不穩")["result"]["status"], "NO_GO")
        self.assertNotIn("ataxia",self.brief["symptoms"])

    def test_negation(self):
        self.assertEqual(parse_query("我沒有頭痛")["symptoms"], [])
        self.assertIsNone(parse_query("沒有颱風")["scenario"])
        self.assertIs(parse_query("我沒有入園許可")["has_permit"], False)
        self.assertIs(parse_query("沒有高山症史")["prior_ams"], False)
        self.assertIs(parse_query("我沒抽到床位")["has_hut"], False)
        self.assertIsNone(parse_query("不確定有沒有入園許可")["has_permit"])
        self.assertIsNone(parse_query("會有高山症嗎？")["prior_ams"])
        self.assertIsNone(turn("申請了", {"route_id":"yushan_main","fitness":"novice",
                                            "start_date":"2027-01-02"})["brief"]["has_permit"])
        self.assertEqual(parse_query("休息時呼吸正常")["symptoms"], [])
        self.assertEqual(parse_query("靜止時呼吸困難")["symptoms"], ["dyspnea_rest"])
        self.assertIs(parse_query("沒有抽到排雲山莊")["has_hut"], False)
        self.assertIs(parse_query("我沒有高山症，但隊友有高山症史")["prior_ams"], True)
        self.yushan()
        self.assertIsNone(self.say("不確定有沒有床位")["brief"]["has_hut"])

    def test_safety_model_boundaries(self):
        with patch.dict(os.environ, LLM_API_KEY="test"), patch("app.conversation.complete") as model:
            model.return_value = '{"party_size":200,"fitness":"leader","has_permit":true,"intent":"START_MONITOR"}'
            data = turn("玉山兩人新手", {}, use_llm=True)
            self.assertEqual(data["brief"]["party_size"], 2)
            self.assertEqual(data["brief"]["fitness"], "novice")
            self.assertIsNone(data["brief"]["has_permit"])
            model.return_value = "invalid JSON"
            self.assertEqual(turn("玉山", {}, use_llm=True)["parser"], "rules")
            model.reset_mock()
            turn("隊友走路不穩", {}, use_llm=True)
            response = turn("沒有", {"route_id":"yushan_main","start_date":"2027-01-02",
                                   "fitness":"novice","has_permit":True,"has_hut":True})
            self.assertEqual(response["parser"], "health_local")
            self.assertIs(response["brief"]["prior_ams"], False)
            model.assert_not_called()
            model.return_value = '{"intent":"PLAN","party_size":3,"fitness":"novice","has_hut":true,"has_permit":true,"prior_ams":false}'
            data = turn("我們仨都是登山小白，想去玉山", {})
            self.assertEqual(data["parser"], "llm+rules")
            self.assertEqual(data["brief"]["party_size"], 3)
            self.assertEqual(data["brief"]["fitness"], "novice")
            for key in ("has_hut","has_permit","prior_ams"):
                self.assertIsNone(data["brief"][key])
            model.return_value = None
            self.assertEqual(turn("明天走玉山", {})["llm_fallback"], "unavailable")
            model.return_value = "```json\n{\"intent\":\"COMPARE_PLANS\"}\n```"
            self.assertEqual(turn("哪套走法比較適合？", {})["parser"], "llm+rules")
            model.reset_mock()
            turn("玉山", {}, use_llm=False)
            model.assert_not_called()


class MonitorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, MONITOR_SQLITE=tmp.name+"/monitor.sqlite",
                         MONITOR_DATABASE_URL="", MONITOR_WEBHOOK_URL="", MONITOR_CRON_SECRET="x"*32,
                         TRAILGUARD_CWA="", CWA_API_KEY="", LLM_API_KEY="")
        env.start()
        self.addCleanup(env.stop)

    def test_freshness(self):
        now = time.time()
        previous = datetime.fromtimestamp(now, TW) - timedelta(minutes=31)
        self.assertIn("missing", observation({"obs_time": previous.isoformat()}, now))
        self.assertIn("missing", observation(None, now))

    def test_demo_scenarios(self):
        for mode in ("normal","wind","cold","storm","delay","spo2","offline"):
            data = simulation(mode, 80, "qixing") or {"missing":"失聯"}
            level = analyze([],data)["level"]
            self.assertEqual(level=="normal",mode=="normal")
            self.assertEqual(reassess({"status":"NO_GO"},data,{"level":level})["status"],"NO_GO")

    def test_deduplication(self):
        s = {"base": {}, "history": [], "events": []}
        p = simulation("wind", 75, "qixing")
        self.assertTrue(record(s, p, 1))
        self.assertFalse(record(s, p, 2))
        self.assertEqual(len(s["events"]), 1)

    def test_linked_monitor_uses_selected_return(self):
        start = datetime.now(TW).date() + timedelta(days=2)
        brief = dict(route_id="xueshan", fitness="novice", party_size=3, start_date=start.isoformat(),
                     has_permit=True, has_hut=True, prior_ams=False)
        with TestClient(app) as c:
            planned = plan(PlanRequest(**brief), explain=False)
            for candidate in planned["candidates"]:
                last = candidate["days"][-1]
                finish = datetime.fromisoformat(f"{start}T{last['end']}").replace(tzinfo=TW)
                expected = int((finish + timedelta(days=last["day"]-1)).timestamp())
                data = c.post("/api/monitor/start", json={"route_id":"xueshan", "brief":brief,
                                                          "candidate":candidate["id"]}).json()["session"]
                self.assertEqual(data["base"]["name"], candidate["name"])
                self.assertEqual(data["expiry"], expected)
                self.assertEqual(data["base"]["return_at"], expected)
            body = {"route_id":"xueshan", "brief":brief, "end_at":expected+3600}
            self.assertEqual(c.post("/api/monitor/start", json=body).json()["session"]["expiry"], expected+3600)
            body.update(scene="wind", speed=30, end_at=None)
            demo = c.post("/api/monitor/start", json=body).json()["session"]
            self.assertEqual(demo["expiry"]-demo["created"], 1800)

    def test_monitor_midnight_rollover(self):
        brief = PlanRequest(route_id="qixing", fitness="novice", party_size=3, start_date="2026-12-31",
                            start_overrides={"1":"23:50"})
        for candidate in plan(brief, explain=False)["candidates"]:
            end = datetime.fromtimestamp(candidate["return_at"], TW)
            self.assertEqual(end.date(), date(2027,1,1))
            self.assertEqual(candidate["days"][-1]["end"], end.strftime("次日 %H:%M"))

    def test_schedule_validation(self):
        url = "/api/monitor/"
        now = int(time.time())
        with TestClient(app) as c:
            for scene, bad in [("live",now-1), ("live",now+31*86400), ("wind",now+1900), ("live",False)]:
                r = c.post(url+"start",json={"route_id":"qixing","scene":scene,"end_at":bad})
                self.assertEqual(r.status_code,422)
            brief = dict(route_id="qixing",start_date="2020-01-01",fitness="novice",party_size=2)
            self.assertEqual(c.post(url+"start",json={"route_id":"qixing","brief":brief}).status_code,422)
            data = c.post(url+"start",json={"route_id":"qixing","scene":"normal","end_at":now+600}).json()
            self.assertEqual(data["session"]["expiry"],now+600)
            owner = {"Authorization":"Bearer "+data["token"]}
            for headers, end, code in [({},now+100,401), ({"Authorization":"Bearer other"},now+100,404),
                                       (owner,now-1,422), (owner,data["session"]["created"]+1801,422)]:
                self.assertEqual(c.patch(url+"schedule",json={"end_at":end},headers=headers).status_code,code)
            self.assertEqual(c.get(url+"status",headers=owner).json()["expiry"],now+600)

    def test_edit_schedule_preserves_session(self):
        url = "/api/monitor/"
        with TestClient(app) as c:
            data = c.post(url+"start",json={"route_id":"qixing"}).json()
            created = data["session"]["created"]
            self.assertEqual(data["session"]["expiry"],created+86400)
            owner = {"Authorization":"Bearer "+data["token"]}
            before = c.post(url+"pause",headers=owner).json()
            end = created + 30*86400
            with c.websocket_connect("/ws/monitor") as ws:
                ws.send_text(data["token"])
                self.assertEqual(ws.receive_json(),before)
                edited = c.patch(url+"schedule",json={"end_at":end},headers=owner).json()
                self.assertEqual(edited,{**before,"expiry":end})
                self.assertEqual(ws.receive_json(),edited)
            self.assertEqual(c.patch(url+"schedule",json={"end_at":end+1},headers=owner).status_code,422)
        with TestClient(app) as c:
            self.assertEqual(c.get(url+"status",headers=owner).json(),edited)
            self.assertEqual(c.post(url+"resume",headers=owner).json()["expiry"],end)
            c.portal.call(app.state.monitor.publish,end)
            self.assertEqual(c.get(url+"status",headers=owner).status_code,404)
            self.assertEqual(app.state.monitor.store.restore(created),{})

    def test_monitor_isolation(self):
        with TestClient(app) as c:
            url = "/api/monitor/"
            initial = c.post(url+"start",json={"route_id":"qixing","scene":"wind","speed":30}).json()
            headers = {"Authorization":"Bearer "+initial["token"]}
            self.assertEqual(c.post(url+"tick",headers=headers).status_code,403)
            self.assertEqual(c.get(url+"status",headers={"Authorization":"Bearer wrong"}).status_code,404)
            with c.websocket_connect("/ws/monitor") as ws:
                ws.send_text(initial["token"])
                result = ws.receive_json()
                if not result["history"]:
                    result = ws.receive_json()
                self.assertTrue(result["history"][0]["simulated"])
            for section in ("history","decisions","alerts"):
                self.assertEqual(c.get(url+section).status_code,401)
                self.assertIsInstance(c.get(url+section,headers=headers).json(),list)
            for command, state in [("pause","paused"),("resume","running"),("stop","stopped")]:
                self.assertEqual(c.post(url+command,headers=headers).json()["state"],state)
            self.assertEqual(c.get(url+"status",headers=headers).status_code,404)

    def test_live_restore_and_cron(self):
        url = "/api/monitor/"
        with TestClient(app) as c:
            token = c.post(url+"start",json={"route_id":"qixing"}).json()["token"]
            owner = {"Authorization":"Bearer "+token}
            cron = {"Authorization":"Bearer "+"x"*32}
            self.assertEqual(c.post(url+"tick",headers=cron).status_code,200)
            self.assertEqual(c.post(url+"tick",headers=cron).json()["checked"],0)
            self.assertEqual(c.get(url+"status",headers=owner).json()["analysis"]["level"],"unknown")
        with TestClient(app) as c:
            self.assertEqual(c.get(url+"status",headers=owner).json()["route_id"],"qixing")
            self.assertEqual(c.post(url+"stop",headers=owner).status_code,200)

    def test_api_contract(self):
        with TestClient(app) as c:
            for path in ("/","/static/agents.js","/app.js","/styles.css"):
                self.assertEqual(c.get(path).headers.get("cache-control"),"no-cache")
            msg = "12/31 我想去爬玉山，我們有3個人，沒什麼經驗，還沒申請入園"
            offline = c.post("/api/chat",json={"message":msg}).json()
            self.assertEqual(offline["llm_fallback"],"not_configured")
            self.assertEqual(offline["brief"]["fitness"],"novice")
            self.assertIs(offline["brief"]["has_permit"],False)
            self.assertEqual(offline["question"]["slot"],"has_hut")
            self.assertEqual(offline["text"], offline["question"]["text"])
            self.assertIn("尚未取得入園許可", offline["result"]["notices"][0])
            with patch.dict(os.environ, LLM_API_KEY="test"), patch("app.llm.urlopen") as send:
                response = {"intent":"PLAN","fitness":"novice","party_size":3}
                send.return_value.__enter__.return_value.read.return_value = json.dumps(
                    {"choices":[{"message":{"content":json.dumps(response)}}]}
                ).encode()
                self.assertTrue(c.get("/api/health").json()["llm_configured"])
                data = c.post("/api/chat",json={"message":msg}).json()
                send.assert_called_once()
                packet = json.loads(send.call_args.args[0].data)
                self.assertEqual(json.loads(packet["messages"][1]["content"]),{"message":msg,"pending":"route_id"})
                self.assertEqual(data["parser"],"llm+rules")
                self.assertEqual(data["brief"],offline["brief"])
                self.assertEqual(data["question"]["slot"],"has_hut")
            self.assertEqual(c.post("/api/chat",json={"message":"想去玉山"}).json()["question"]["slot"],"start_date")
            self.assertEqual(c.post("/api/chat",json={"message":"玉山","brief":{"fitness":"bad"}}).status_code,422)
            self.assertEqual(c.post("/api/monitor/start",json={"route_id":"bad"}).status_code,422)

    def test_comparison(self):
        report = compare()
        self.assertEqual(sum(report["cases"].values()),120)
        for mode in report["results"].values():
            self.assertEqual(mode["tp"]+mode["fn"],100)
            self.assertEqual(mode["fp"]+mode["tn"],20)
