# api_handler

همه‌ی APIهای CRM از اینجا رد می‌شن و آدرس و کلیدشون توی `config.json` هست.

```python
from api_handler import call_api

r = call_api("sms", "send", phone="09123456789", message="سلام")
# r["ok"], r["status"], r["detail"], r["data"], r["result"]
```

## اضافه کردن API
زیر `apis` یک بخش جدید بساز (`base_url`، `api_key`، `endpoints`). کد لازم نیست.

- `test: true` یعنی چیزی ارسال نمی‌شه. برای ارسال واقعی `false` کن.
- آدرس نهایی = `base_url` + `path`.
- `{api_key}`، مقدارهای `vars` و هر چیزی که به `call_api` بدی توی `path`، `headers` و `body` جا می‌گیره.
- `success`: مثلا `{"field": "status", "equals": 1}`. خالی باشه هر HTTP 2xx موفقه.
- `result_field`: فیلدی از جواب که لازم داری، مثلا `data.id`.
- `format`: `json` یا `form`. در `GET` مقدارهای `body` می‌رن توی آدرس.
- SOAP، آپلود فایل یا امضای خاص کد جدا می‌خواد.
- `config.json` کلید داره، توی git نذار.
