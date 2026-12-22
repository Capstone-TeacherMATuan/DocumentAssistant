"""Provider strategies. Remote operations are restricted to official sandbox hosts."""
import json
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .errors import C03Error, ProviderNotConfiguredError
from .payment_wire import amount_vnd, authentic, digest, object_json, owner, verify

VN = timezone(timedelta(hours=7))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def safe_code(value):
    return str(value) if re.fullmatch(r"-?[0-9]{1,10}", str(value)) else "unknown"


class ProviderError(C03Error):
    def __init__(self, provider, operation, code):
        self.provider = provider
        super().__init__(f"{provider} {operation}: {safe_code(code)}", code="sandbox_provider_error", http_status=502)


class PaymentProvider(Protocol):
    name: str
    merchant: str

    def reference(self, payment_id: uuid.UUID, now: datetime) -> str: ...
    def create_payment(self, order: dict) -> str: ...
    def query_transaction(self, order: dict) -> dict: ...
    def callback(self, query: bytes, body: bytes, now: datetime) -> dict: ...
    def refund(self, order: dict, request_id: str, amount: int, reason: str) -> dict: ...
    def query_refund(self, order: dict, request_id: str) -> dict: ...
    def browser_return(self, fields: dict[str, str]) -> tuple[int, str]: ...


def vn_date(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    return value.astimezone(VN).strftime("%Y%m%d%H%M%S")


def utcnow():
    return datetime.now(timezone.utc)


def safe_https(url, hosts):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname not in hosts or parsed.username or parsed.password or parsed.port not in (None, 443):
        raise ValueError("invalid_sandbox_endpoint")
    return url


class SandboxProvider:
    def __init__(self, name):
        self.name = name
        required = REQUIRED[name]
        missing = [key for key in required if not os.getenv(key)]
        if os.getenv("PAYMENT_ENV") != "sandbox":
            missing.insert(0, "PAYMENT_ENV=sandbox")
        if missing:
            raise ProviderNotConfiguredError(name, missing)

    def config(self, key, default=None):
        return os.getenv(self.name.upper() + "_" + key) or default

    def reference(self, payment_id, now):
        return payment_id.hex.upper()

    def post(self, operation, url, payload):
        try:
            url = safe_https(url, self.hosts)
            req = Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
            with build_opener(NoRedirect).open(req, timeout=15) as response:
                return object_json(response.read(65537))
        except HTTPError as exc:
            raise ProviderError(self.name, operation, exc.code) from None
        except (URLError, TimeoutError, OSError, ValueError):
            raise ProviderError(self.name, operation, "unknown") from None

    def gateway(self, url):
        if not isinstance(url, str):
            raise ProviderError(self.name, "gateway", "unknown")
        try:
            return safe_https(url, self.gateway_hosts)
        except ValueError:
            raise ProviderError(self.name, "gateway", "unknown") from None

    def callback(self, query, body, now):
        fields = verify(self.name, query, body, self.callback_secret, getattr(self, "access_key", ""))
        return self.normalize(fields, now)

    def browser_return(self, fields):
        if self.name == "vnpay":
            query, body = urlencode(fields).encode(), b""
        else:
            query, body = b"", json.dumps(fields).encode()
        result = self.callback(query, body, utcnow())
        return result["amount_minor"], result["status"]

    def verify_callback_signature(self, payload):
        self.callback(payload.get("query", b""), payload.get("body", b""), utcnow())
        return True

    def normalize(self, fields, now):
        merchant, order = owner(self.name, fields)
        if merchant != self.merchant:
            raise ValueError("merchant_mismatch")
        if fields.get("vnp_CurrCode",fields.get("currency","VND"))!="VND":
            raise ValueError("currency_mismatch")
        txn, status, paid = self.callback_status(fields, now)
        return self.normalized(order, txn, amount_vnd(self.name, fields), status, paid)

    def normalized(self, order, txn, amount, status, paid):
        return dict(provider=self.name, order_ref=order, txn_ref=str(txn), amount_minor=amount,
                    currency="VND", status=status, paid_at=paid, event_time=paid)


class VNPayProvider(SandboxProvider):
    hosts = gateway_hosts = {"sandbox.vnpayment.vn"}

    def __init__(self):
        super().__init__("vnpay")
        self.merchant = self.config("TMN_CODE")
        self.callback_secret = self.config("HASH_SECRET")

    def create_payment(self, order):
        params = dict(vnp_Version="2.1.0", vnp_Command="pay", vnp_TmnCode=self.merchant,
                      vnp_Amount=order["amount_minor"] * 100, vnp_CurrCode="VND",
                      vnp_TxnRef=order["provider_order_ref"], vnp_Locale="vn", vnp_OrderType="other",
                      vnp_OrderInfo="DocumentAssistant sandbox " + order["provider_order_ref"],
                      vnp_ReturnUrl=self.config("RETURN_URL"), vnp_IpAddr=order.get("client_ip", "127.0.0.1"),
                      vnp_CreateDate=vn_date(order["created_at"]), vnp_ExpireDate=vn_date(order["expires_at"]))
        target = safe_https(self.config("PAYMENT_URL"), self.hosts)
        query = urlencode(sorted(params.items()))
        return self.gateway(target + "?" + query + "&vnp_SecureHash=" + digest(self.callback_secret, query, "sha512"))

    def callback_status(self, fields, now):
        code = str(fields["vnp_ResponseCode"])
        state = str(fields["vnp_TransactionStatus"])
        value = fields.get("vnp_PayDate")
        paid = datetime.strptime(value, "%Y%m%d%H%M%S").replace(tzinfo=VN) if value else now
        return fields["vnp_TransactionNo"], ("succeeded" if code == state == "00" else "failed" if code != "00" else "pending"), paid

    def _transaction_api(self, operation, order, **extra):
        fields = dict(vnp_RequestId=extra.pop("vnp_RequestId", uuid.uuid4().hex), vnp_Version="2.1.0",
                      vnp_Command=operation, vnp_TmnCode=self.merchant, vnp_TxnRef=order["provider_order_ref"],
                      vnp_TransactionDate=vn_date(order["created_at"]), vnp_CreateDate=vn_date(utcnow()),
                      vnp_IpAddr="127.0.0.1", vnp_OrderInfo="DocumentAssistant sandbox", **extra)
        keys = ("vnp_RequestId","vnp_Version","vnp_Command","vnp_TmnCode")
        keys += (("vnp_TransactionType","vnp_TxnRef","vnp_Amount","vnp_TransactionNo","vnp_TransactionDate","vnp_CreateBy")
                 if operation=="refund" else ("vnp_TxnRef","vnp_TransactionDate"))
        keys += ("vnp_CreateDate","vnp_IpAddr","vnp_OrderInfo")
        fields["vnp_SecureHash"] = digest(self.callback_secret,"|".join(str(fields[k]) for k in keys),"sha512")
        return self.post(operation,self.config("QUERY_URL","https://sandbox.vnpayment.vn/merchant_webapi/api/transaction"),fields)

    def query_transaction(self, order):
        reply = self._transaction_api("querydr", order)
        if str(reply.get("vnp_ResponseCode")) != "00":
            return self.normalized(order["provider_order_ref"],"0",None,"unknown",utcnow())
        keys = ("vnp_ResponseId","vnp_Command","vnp_ResponseCode","vnp_Message","vnp_TmnCode","vnp_TxnRef",
                "vnp_Amount","vnp_BankCode","vnp_PayDate","vnp_TransactionNo","vnp_TransactionType",
                "vnp_TransactionStatus","vnp_OrderInfo","vnp_PromotionCode","vnp_PromotionAmount")
        signed = "|".join(str(reply.get(k) if reply.get(k) is not None else "") for k in keys)
        if not authentic(digest(self.callback_secret,signed,"sha512"),reply.get("vnp_SecureHash")):
            raise ProviderError(self.name,"query_signature","unknown")
        return self.normalize(reply,utcnow())

    def refund(self, order, request_id, amount, reason):
        return self._transaction_api("refund",order,vnp_RequestId=request_id,vnp_Amount=amount*100,
                                     vnp_TransactionType="02" if amount==order["amount_minor"] else "03",
                                     vnp_TransactionNo=order["provider_txn_ref"],vnp_CreateBy="C03Sandbox")

    def query_refund(self, order, request_id):
        raise NotImplementedError("VNPay PAY documents querydr by payment reference; refund status needs merchant reconciliation")


class MoMoProvider(SandboxProvider):
    hosts = gateway_hosts = {"test-payment.momo.vn"}

    def __init__(self):
        super().__init__("momo")
        self.merchant = self.config("PARTNER_CODE")
        self.access_key = self.config("ACCESS_KEY")
        self.callback_secret = self.config("SECRET_KEY")

    def signed_post(self, operation, fields, signed_keys, endpoint=None):
        data = dict(fields, partnerCode=self.merchant)
        data["signature"] = digest(self.callback_secret, "accessKey=" + self.access_key + "&" +
                                   "&".join(f"{k}={data[k]}" for k in sorted(signed_keys)))
        return self.post(operation,endpoint or "https://test-payment.momo.vn/v2/gateway/api/"+operation,data)

    def create_payment(self, order):
        ref = order["provider_order_ref"]
        fields = dict(orderId=ref, requestId=ref, amount=order["amount_minor"], orderInfo="DocumentAssistant sandbox",
                      redirectUrl=self.config("REDIRECT_URL"),ipnUrl=order.get("callback_url") or self.config("IPN_URL"),
                      requestType=self.config("REQUEST_TYPE","payWithATM"),extraData="",lang="vi",autoCapture=True,
                      partnerName="DocumentAssistant",storeId="C03")
        keys = set(fields)-{"lang","autoCapture","partnerName","storeId"}|{"partnerCode"}
        result = self.signed_post("create",fields,keys,self.config("CREATE_URL"))
        if str(result.get("resultCode")) != "0":
            raise ProviderError(self.name,"create",result.get("resultCode"))
        if result.get("orderId") != ref or result.get("partnerCode") != self.merchant:
            raise ProviderError(self.name,"create_identity","unknown")
        return self.gateway(result.get("payUrl"))

    def callback_status(self, fields, now):
        code = str(fields["resultCode"])
        status = ("succeeded" if code=="0" else "cancelled" if code=="1006" else "expired" if code=="1005"
                  else "failed" if code in {"1001","1002","1004","1017"} else "pending")
        return fields["transId"],status,datetime.fromtimestamp(int(fields["responseTime"])/1000,timezone.utc)

    def query_transaction(self, order):
        ref = order["provider_order_ref"]
        result = self.signed_post("query",dict(orderId=ref,requestId=uuid.uuid4().hex,lang="vi"),
                                  ("partnerCode","orderId","requestId"),self.config("QUERY_URL"))
        if result.get("orderId")!=ref or result.get("partnerCode")!=self.merchant:
            raise ProviderError(self.name,"query_identity",result.get("resultCode"))
        if "amount" not in result or "transId" not in result or "responseTime" not in result:
            normalized = self.normalized(ref,"0",None,"unknown",utcnow())
        else:
            normalized = self.normalize(result,utcnow())
        return dict(normalized, result_code=safe_code(result.get("resultCode")),
                    payment_method=result.get("payType"))

    def refund(self, order, request_id, amount, reason):
        data = dict(orderId=request_id,requestId=request_id,transId=int(order["provider_txn_ref"]),
                    amount=amount,description=reason,lang="vi")
        return self.signed_post("refund",data,set(data)-{"lang"}|{"partnerCode"})

    def query_refund(self, order, request_id):
        return self.signed_post("refund/query",dict(orderId=request_id,requestId=uuid.uuid4().hex,lang="vi"),
                                ("partnerCode","orderId","requestId"))


class ZaloPayProvider(SandboxProvider):
    hosts = {"sb-openapi.zalopay.vn"}
    gateway_hosts = {"sb-openapi.zalopay.vn","sbgateway.zalopay.vn","sandbox.zalopay.com.vn","sbpayment.zalopay.vn","sandbox.zalopay.vn","sbgateway.zalopay.com.vn","qcgateway.zalopay.vn"}

    def __init__(self):
        super().__init__("zalopay")
        self.merchant = self.config("APP_ID")
        self.secret = self.config("KEY1")
        self.callback_secret = self.config("KEY2")

    def reference(self, payment_id, now):
        return now.astimezone(VN).strftime("%y%m%d") + "_" + payment_id.hex

    def create_payment(self, order):
        preferred = self.config("PREFERRED_PAYMENT_METHOD", "")
        data = dict(app_id=int(self.merchant), app_trans_id=order["provider_order_ref"], app_user="C03Sandbox",
                    app_time=int(utcnow().timestamp()*1000),amount=order["amount_minor"],
                    description="DocumentAssistant sandbox",item="[]",bank_code="",
                    embed_data=json.dumps({"redirecturl":self.config("REDIRECT_URL"),
                                           "preferred_payment_method":[preferred] if preferred else []},separators=(",",":")),
                    callback_url=order.get("callback_url") or self.config("CALLBACK_URL"))
        keys = ("app_id","app_trans_id","app_user","amount","app_time","embed_data","item")
        data["mac"] = digest(self.secret,"|".join(str(data[k]) for k in keys))
        result = self.post("create",self.config("CREATE_URL"),data)
        if str(result.get("return_code")) != "1":
            raise ProviderError(self.name,"create",result.get("sub_return_code",result.get("return_code")))
        return self.gateway(result.get("order_url"))

    def callback_status(self, fields, now):
        stamp = fields.get("server_time") or fields.get("app_time")
        return fields["zp_trans_id"],"succeeded",datetime.fromtimestamp(int(stamp)/1000,timezone.utc)

    def browser_return(self, fields):
        keys = ("appid", "apptransid", "pmcid", "bankcode", "amount", "discountamount", "status")
        signed_value = "|".join(fields[key] for key in keys)
        if fields["appid"] != self.merchant or not authentic(
            digest(self.callback_secret, signed_value), fields.get("checksum")
        ):
            raise ValueError("invalid_zalopay_return")
        status = {"1": "succeeded", "2": "failed"}.get(fields["status"], "pending")
        return amount_vnd(self.name, fields), status

    def query_transaction(self, order):
        ref = order["provider_order_ref"]
        mac = digest(self.secret,f"{self.merchant}|{ref}|{self.secret}")
        reply = self.post("query",self.config("QUERY_URL","https://sb-openapi.zalopay.vn/v2/query"),
                          dict(app_id=int(self.merchant),app_trans_id=ref,mac=mac))
        code = str(reply.get("return_code"))
        sub_code = str(reply.get("sub_return_code"))
        status = ("succeeded" if code=="1" else "pending" if code=="3" else
                  "expired" if code=="2" and sub_code=="-54" else
                  "attempt_failed" if code=="2" and sub_code in {"-63","-217","-332","-333"} else "unknown")
        now = utcnow()
        stamp = reply.get("server_time")
        amount = reply.get("amount") if status=="succeeded" else order.get("amount_minor") if status=="expired" else None
        normalized = self.normalized(ref,reply.get("zp_trans_id") or "0",amount,
                                     status,datetime.fromtimestamp(int(stamp)/1000,timezone.utc) if stamp else now)
        return dict(normalized, result_code=safe_code(code), sub_result_code=safe_code(sub_code))

    def refund(self, order, request_id, amount, reason):
        data = dict(app_id=int(self.merchant),m_refund_id=request_id,zp_trans_id=int(order["provider_txn_ref"]),
                    amount=amount,description=reason,timestamp=int(utcnow().timestamp()*1000))
        data["mac"] = digest(self.secret,"|".join(str(data[k]) for k in
                             ("app_id","zp_trans_id","amount","description","timestamp")))
        return self.post("refund","https://sb-openapi.zalopay.vn/v2/refund",data)

    def query_refund(self, order, request_id):
        stamp = int(utcnow().timestamp()*1000)
        return self.post("query_refund","https://sb-openapi.zalopay.vn/v2/query_refund",
                         dict(app_id=int(self.merchant),m_refund_id=request_id,timestamp=stamp,
                              mac=digest(self.secret,f"{self.merchant}|{request_id}|{stamp}")))


REQUIRED = {
    "vnpay": ("VNPAY_TMN_CODE","VNPAY_HASH_SECRET","VNPAY_PAYMENT_URL","VNPAY_RETURN_URL"),
    "momo": ("MOMO_PARTNER_CODE","MOMO_ACCESS_KEY","MOMO_SECRET_KEY","MOMO_CREATE_URL","MOMO_REDIRECT_URL","MOMO_IPN_URL"),
    "zalopay": ("ZALOPAY_APP_ID","ZALOPAY_KEY1","ZALOPAY_KEY2","ZALOPAY_CREATE_URL","ZALOPAY_REDIRECT_URL","ZALOPAY_CALLBACK_URL"),
}
SANDBOX_PROVIDERS = {"vnpay": VNPayProvider, "momo": MoMoProvider, "zalopay": ZaloPayProvider}
