from fastapi import FastAPI, status, Request, HTTPException
from pydantic import BaseModel, Field
from typing import Optional, Any
from datetime import datetime
from fastapi.responses import JSONResponse
from enum import Enum

app = FastAPI()

carriers = [
    {"id": 1, "code": "GHN", "name": "Giao Hang Nhanh", "max_weight_capacity": 5000, "status": "ACTIVE"},
    {"id": 2, "code": "GHTK", "name": "Giao Hang Tiet Kiem", "max_weight_capacity": 3000, "status": "ACTIVE"},
    {"id": 3, "code": "VTP", "name": "Viettel Post", "max_weight_capacity": 10000, "status": "SUSPENDED"}
]

shipments = [
    {
        "id": 1,
        "carrier_id": 1,
        "order_reference": "ORD-2026-001",
        "total_weight": 4200,
        "dispatch_date": "2026-07-01",
        "shift": "MORNING"
    }
]

class BaseResponse(BaseModel):
    status_code: int
    message: Optional[str]
    data: Optional[Any]
    error: Optional[Any]
    timestamp: str
    path: str

def create_response(status_code, message, data, error, timestamp, path):
    return BaseResponse(
        status_code = status_code,
        message = message,
        data = data,
        error = error,
        timestamp = timestamp,
        path = path
    )

def get_data_index(data_in, item_id):
    for i, v in enumerate(data_in):
        if v["id"] == item_id:
            return i
    return -1

class CarrierStatus(str, Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    SUSPENDED = "SUSPENDED"

class CreateCarrier(BaseModel):
    id: int
    code: str
    name: str = Field(min_length=3)
    max_weight_capacity: int = Field(gt=0)
    status: CarrierStatus

class UpdateCarrier(BaseModel):
    code: Optional[str] = None
    name: Optional[str] = Field(None, min_length=3)
    max_weight_capacity: Optional[int] = Field(None, gt=0)
    status: Optional[CarrierStatus] = None

class ShiftType(str, Enum):
    MORNING = "MORNING"
    AFTERNOON = "AFTERNOON"
    NIGHT = "NIGHT"

class CreateShipment(BaseModel):
    carrier_id: int
    order_reference: str
    total_weight: int = Field(gt=0)
    dispatch_date: str
    shift: ShiftType


@app.post("/carriers")
def create_carrier(new_carrier: CreateCarrier, request: Request):
    if get_data_index(carriers, new_carrier.id) >= 0:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Id đã tồn tại")
    
    for c in carriers:
        if c["code"] == new_carrier.code:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="code không được trùng lặp")

    carriers.append(new_carrier.model_dump())
    return create_response(
        status.HTTP_201_CREATED,
        "Đã thêm thành công",
        new_carrier.model_dump(),
        None,
        datetime.now().isoformat(),
        request.url.path
    )

@app.get("/carriers")
def get_all_carriers(
    request: Request,
    keyword: Optional[str] = None,
    status_filter: Optional[CarrierStatus] = None,
    min_weight: Optional[int] = None
):
    filtered_carriers = carriers.copy()
    
    if keyword:
        kw = keyword.lower()
        filtered_carriers = [c for c in filtered_carriers if kw in c["code"].lower() or kw in c["name"].lower()]
        
    if status_filter:
        filtered_carriers = [c for c in filtered_carriers if c["status"] == status_filter.value]
        
    if min_weight is not None:
        filtered_carriers = [c for c in filtered_carriers if c["max_weight_capacity"] >= min_weight]

    return create_response(
        status.HTTP_200_OK,
        "Hiển thị thành công",
        filtered_carriers,
        None,
        datetime.now().isoformat(),
        request.url.path
    )

@app.get("/carriers/{carrier_id}")
def get_carrier_by_id(carrier_id: int, request: Request):
    data_index = get_data_index(carriers, carrier_id)
    if data_index == -1:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Carrier not found")
    return create_response(
        status.HTTP_200_OK,
        "Hiển thị thành công",
        carriers[data_index],
        None,
        datetime.now().isoformat(),
        request.url.path
    )

@app.put("/carriers/{carrier_id}")
def update_carrier(carrier_id: int, new_data: UpdateCarrier, request: Request):
    data_index = get_data_index(carriers, carrier_id)
    if data_index == -1:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Carrier not found")
    
    current_carrier_data = carriers[data_index]
    updated_fields = new_data.model_dump(exclude_unset=True)
    
    if "code" in updated_fields:
        for c in carriers:
            if c["code"] == updated_fields["code"] and c["id"] != carrier_id:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="code không được trùng lặp")

    current_carrier_data.update(updated_fields)
    return create_response(
        status.HTTP_200_OK,
        "Cập nhật thành công",
        current_carrier_data,
        None,
        datetime.now().isoformat(),
        request.url.path
    )

@app.delete("/carriers/{carrier_id}")
def delete_carrier(carrier_id: int, request: Request):
    data_index = get_data_index(carriers, carrier_id)
    if data_index == -1:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Carrier not found")
    carriers.pop(data_index)
    return JSONResponse(status_code=status.HTTP_204_NO_CONTENT, content=None)


@app.post("/shipments")
def create_shipment(new_shipment: CreateShipment, request: Request):
    carrier_index = get_data_index(carriers, new_shipment.carrier_id)
    if carrier_index == -1:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Đối tác vận chuyển không tồn tại")
        
    carrier = carriers[carrier_index]
    if carrier["status"] != "ACTIVE":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Đối tác vận chuyển không ở trạng thái ACTIVE")
        
    if new_shipment.total_weight > carrier["max_weight_capacity"]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Khối lượng chuyến hàng vượt quá tải trọng tối đa")
        
    for s in shipments:
        if s["carrier_id"] == new_shipment.carrier_id and s["dispatch_date"] == new_shipment.dispatch_date and s["shift"] == new_shipment.shift:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Đối tác đã được xếp lịch trong ngày và ca làm việc này")
            
    new_id = max([s["id"] for s in shipments]) + 1 if shipments else 1
    
    shipment_dict = new_shipment.model_dump()
    shipment_dict["id"] = new_id
    shipments.append(shipment_dict)
    
    return create_response(
        status.HTTP_201_CREATED,
        "Khởi tạo chuyến giao hàng thành công",
        shipment_dict,
        None,
        datetime.now().isoformat(),
        request.url.path
    )

@app.get("/shipments")
def get_all_shipments(request: Request):
    return create_response(
        status.HTTP_200_OK,
        "Hiển thị danh sách chuyến giao hàng thành công",
        shipments,
        None,
        datetime.now().isoformat(),
        request.url.path
    )


@app.exception_handler(HTTPException)
def exception_HTTP_handler(request: Request, exc: HTTPException):
    response = create_response(
        exc.status_code,
        "Failed",
        None,
        exc.detail,
        datetime.now().isoformat(),
        request.url.path
    )
    return JSONResponse(status_code=response.status_code, content=response.model_dump())

@app.exception_handler(Exception)
def exception_general_handler(request: Request, exc: Exception):
    response = create_response(
        status.HTTP_500_INTERNAL_SERVER_ERROR,
        None,
        None,
        str(exc),
        datetime.now().isoformat(),
        request.url.path
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=response.model_dump()
    )