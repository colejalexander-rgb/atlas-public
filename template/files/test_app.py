import json, threading, unittest, urllib.error, urllib.request
import app


class Page(unittest.TestCase):
    def setUp(self):
        self.server = app.server(0); self.addCleanup(self.server.server_close)
        threading.Thread(target=self.server.serve_forever,args=(.02,),daemon=True).start(); self.addCleanup(self.server.shutdown)

    def get(self, path, **headers):
        request = urllib.request.Request(f"http://127.0.0.1:{self.server.server_port}{path}",headers=headers)
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request,timeout=10) as answer: return answer.status,answer.read().decode()
        except urllib.error.HTTPError as error:
            with error: return error.code,error.read().decode()

    def test_the_page_names_the_project(self):
        """START-1 in SPEC.md, as far as it goes without a browser."""
        status,page = self.get("/")
        self.assertEqual(status,200); self.assertIn("<h1>{{atlas:name}}</h1>",page)

    def test_the_program_answers(self):
        status,text = self.get("/health")
        self.assertEqual((status,json.loads(text)),(200,{"status":"ok"}))

    def test_no_other_file_is_served(self):
        for path in ("/app.py","/../README.md","/.git/config"):
            with self.subTest(path): self.assertEqual(self.get(path)[0],404)

    def test_another_name_for_this_address_is_refused(self):
        self.assertEqual(self.get("/",Host="elsewhere.example")[0],403)


if __name__=="__main__": unittest.main()
