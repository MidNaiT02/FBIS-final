"""Regression coverage for the final team architecture. All writes use temporary copies."""
import os
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
import app


class CRMTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.addCleanup(setattr, app, "DB", app.DB)
        app.DB = shutil.copy(Path(__file__).resolve().parents[1]/"data/qazaq_republic.db", folder+"/test.db")
        self.api = self.enterContext(TestClient(app.app))
        self.conn = sqlite3.connect(app.DB)
        self.addCleanup(self.conn.close)
        self.manager = self.login("manager", "manager123")
        self.operator = self.login("operator", "operator123")
        self.vip = self.login("customer", "customer123")

    def login(self, username, password):
        r = self.api.post("/api/login",json=dict(username=username,password=password))
        self.assertEqual(r.status_code,200,r.text)
        return {"Authorization":"Bearer "+r.json()["token"]}

    def fresh(self):
        r = self.api.post("/api/register",json=dict(name="Test Customer", phone="+77000001234",
                    city="Almaty", username="crmtest", password="crmtest-password"))
        self.assertEqual(r.status_code,200,r.text)
        return self.login("crmtest","crmtest-password")

    def profile(self, cid):
        r = self.api.get(f"/api/crm/customers/{cid}",headers=self.manager)
        self.assertEqual(r.status_code,200,r.text)
        return r.json()

    def staff_basket(self, cid, **extra):
        p = self.profile(cid)
        return dict(dict(customer_name=p["name"],phone=p["phone"],city=p["city"],variant_id=1,quantity=2),**extra)

    def post(self,path,headers,basket,status=200):
        r = self.api.post(path,headers=headers,json=basket)
        self.assertEqual(r.status_code,status,r.text)
        return r.json()

    def deliver(self, oid, buyer=None):
        if buyer:
            self.post(f"/api/orders/{oid}/pay",buyer,{"method":"card"})
        for state in ("packed","shipped","delivered"):
            r = self.api.patch(f"/api/orders/{oid}/status",headers=self.manager,json={"status":state})
            self.assertEqual(r.status_code,200,r.text)

    def test_segments_counts_and_search(self):
        d = self.api.get("/api/crm/segments",headers=self.manager).json()
        self.assertEqual(d["summary"],{"New":1296,"Regular":5946,"VIP":258})
        self.assertEqual((d["total"],d["repeat"],d["valuable"]),(7500,1232,624))
        for cid,expected,n in [(1520,"New",0),(7,"Regular",1),(3,"Regular",2),(9,"VIP",3),(1,"VIP",4)]:
            p = self.profile(cid)
            self.assertEqual((p["segment"],p["delivered_orders"],p["repeat"]),(expected,n,n>=2))
            self.assertEqual(bool(p["promotion"]),expected=="VIP")
        d=self.api.get("/api/crm/segments?q=Customer%20007",headers=self.operator).json()
        self.assertEqual(d["customers"][0]["customer_id"],7)
        p=self.api.get("/api/crm/segments?segment=VIP&limit=20&offset=99999",headers=self.manager).json()
        self.assertEqual((p["offset"],len(p["customers"])),(240,18))

    def test_valuable_cutoff_and_individual_history(self):
        positive = [x[0] for x in self.conn.execute("SELECT SUM(total) FROM Orders WHERE status='delivered' GROUP BY customer_id HAVING SUM(total)>0 ORDER BY SUM(total) DESC")]
        cutoff=positive[(len(positive)+9)//10-1]
        self.assertEqual(cutoff,84600)
        d=self.api.get("/api/crm/segments?valuable_only=true",headers=self.manager).json()
        self.assertEqual(d["matches"],sum(x>=cutoff for x in positive))
        self.assertTrue(self.profile(9)["valuable"])
        self.assertEqual(self.profile(3)["lifetime_value"],29700)
        p=self.profile(9)
        self.assertEqual((p["delivered_orders"],p["lifetime_value"],len(p["orders"])),(3,140100,3))
        self.assertEqual(set(o["order_id"] for o in p["orders"]),{11,114,152})
        self.assertEqual(self.profile(1520)["orders"][0]["status"],"cancelled")

    def test_vip_customer_multi_item_and_payment(self):
        b={"address":"Demo street 1","items":[{"variant_id":1,"quantity":1},{"variant_id":2,"quantity":1}],
           "customer_name":"Alternate recipient","phone":"+77000000000","total":1,"discount_amount":999999}
        p = self.post("/api/checkout/preview",self.vip,b)
        self.assertEqual((p["subtotal"],p["discount_amount"],p["total"],p["promo_code"]),(19800,1980,17820,"LOYAL10"))
        r = self.post("/api/orders",self.vip,dict(b,promo_code=" loyal10 "))
        self.assertEqual((r["total"],r["payment_status"],r["customer_id"]),(17820,"pending",1))
        oid=r["order_id"]
        self.assertEqual(self.profile(1)["lifetime_value"],104500)
        self.deliver(oid,self.vip)
        self.assertEqual(self.profile(1)["lifetime_value"],122320)
        row=self.conn.execute("SELECT amount,status FROM Payments WHERE order_id=?",(oid,)).fetchone()
        self.assertEqual(row,(17820,"paid"))
        saved=self.profile(1)["orders"][0]
        self.assertEqual((saved["subtotal"],saved["promo_code"],saved["discount_amount"],saved["total"]),(19800,"LOYAL10",1980,17820))
        self.assertEqual(self.profile(1)["orders_365d"],1)

    def test_non_vip_code_rejected_even_with_spoofed_vip_recipient(self):
        buyer=self.fresh()
        before=self.conn.execute("SELECT COUNT(*) FROM Orders").fetchone()[0]
        b=dict(address="Demo street 1",variant_id=1,quantity=1,promo_code="LOYAL10",
               customer_name="Customer 001",phone=self.profile(1)["phone"],customer_id=1,segment="VIP")
        for path in ("/api/checkout/preview","/api/orders"):
            self.post(path,buyer,b,403)
        for cid in (1520,7,3):
            for path in ("/api/checkout/preview","/api/orders"):
                self.post(path,self.operator,self.staff_basket(cid,promo_code="LOYAL10"),403)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM Orders").fetchone()[0],before)
        self.assertIsNone(self.post("/api/checkout/preview",buyer,dict(b,promo_code=""))["promotion"])

    def test_three_delivery_transition_and_cancel(self):
        buyer=self.fresh()
        b=dict(address="Demo street 1",variant_id=1,quantity=1)
        for n,tier in [(0,"New"),(1,"Regular"),(2,"Regular")]:
            self.assertEqual(self.api.get("/api/me",headers=buyer).json()["segment"],tier)
            r=self.post("/api/orders",buyer,b)
            self.assertIsNone(r["promo_code"])
            self.assertEqual(self.api.get("/api/me",headers=buyer).json()["segment"],tier)
            self.deliver(r["order_id"],buyer)
        self.assertEqual(self.api.get("/api/me",headers=buyer).json()["segment"],"VIP")
        r=self.post("/api/orders",buyer,b)
        self.assertEqual((r["total"],r["promo_code"]),(8910,"LOYAL10"))
        self.post(f"/api/orders/{r['order_id']}/pay",buyer,{"method":"wallet"})
        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses=list(pool.map(lambda _:self.api.patch(f"/api/orders/{r['order_id']}/status",headers=self.manager,json={"status":"cancelled"}).status_code,range(2)))
        self.assertEqual(sorted(statuses),[200,409])
        p=self.profile(r["customer_id"])
        self.assertEqual((p["delivered_orders"],p["orders_365d"],p["lifetime_value"]),(3,3,29700))
        self.assertEqual((p["orders"][0]["promo_code"],p["orders"][0]["payment_status"]),("LOYAL10","refunded"))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM InventoryMovements WHERE reference_type='order' AND reference_id=? AND movement_type='order_cancellation'",(r["order_id"],)).fetchone()[0],1)

    def test_staff_identity_and_normalization(self):
        b=self.staff_basket(9,customer_name="Another name",promo_code="LOYAL10")
        for path in ("/api/checkout/preview","/api/orders"):
            self.post(path,self.operator,b,409)
        b["customer_name"]="  CUSTOMER   009  "
        b["phone"]=b["phone"].replace(" ","")
        r=self.post("/api/orders",self.operator,b)
        self.assertEqual((r["total"],r["customer_id"]),(17820,9))
        self.assertEqual(self.profile(9)["name"],"Customer 009")
        self.conn.execute("INSERT INTO Customers(name,phone,city,created_at) VALUES(?,?,?,?)",("Duplicate",b["phone"],"Almaty","2026-01-01"))
        self.conn.commit()
        self.post("/api/checkout/preview",self.operator,b,409)

    def test_inactive_offer_and_stock_failure(self):
        self.conn.execute("UPDATE Promotions SET active=0")
        self.conn.commit()
        b=self.staff_basket(9)
        self.assertIsNone(self.post("/api/checkout/preview",self.operator,b)["promotion"])
        self.post("/api/orders",self.operator,dict(b,promo_code="LOYAL10"),422)
        self.assertIsNone(self.api.get("/api/crm/segments",headers=self.manager).json()["promotion"])
        self.conn.execute("UPDATE Promotions SET active=1")
        self.conn.commit()
        # Choose an excessive cart that no single store can fulfill without tampering with the ledger.
        b["quantity"]=20
        before=self.conn.execute("SELECT COUNT(*) FROM Orders").fetchone()[0]
        self.post("/api/orders",self.operator,b,409)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM Orders").fetchone()[0],before)
        self.post("/api/orders",self.operator,dict(b,promo_code="LOYAL10 LOYAL10"),422)

    def test_roles_and_integrity(self):
        store=self.login("store01","store01")
        for path in ("/api/crm/segments","/api/crm/customers/9"):
            for headers in (store,self.vip):
                self.assertEqual(self.api.get(path,headers=headers).status_code,403)
        self.assertEqual(self.api.get("/api/crm/customers/999999",headers=self.manager).status_code,404)
        self.assertEqual(self.conn.execute("PRAGMA integrity_check").fetchone()[0],"ok")
        self.assertEqual(self.conn.execute("PRAGMA foreign_key_check").fetchall(),[])
        self.post("/api/checkout/preview",store,self.staff_basket(9),403)

if __name__=="__main__":
    unittest.main(verbosity=2)
