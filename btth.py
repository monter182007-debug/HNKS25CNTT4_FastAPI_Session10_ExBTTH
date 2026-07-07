from fastapi import FastAPI, status, HTTPException, Depends, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy import create_engine, Column, Integer, String
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from pydantic import BaseModel
from typing import Any, Optional
from datetime import datetime

DATABASE_URL = "mysql+pymysql://root:123456@localhost:3306/ecommerce_db"
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class ShipmentModel(Base):
    __tablename__ = "shipments"
    id = Column(Integer, primary_key=True)
    tracking_number = Column(String(50), unique=True, nullable=False)
    status = Column(String(50), default="PREPARING")

Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

app = FastAPI()

class BaseResponse(BaseModel):
    success: bool
    status_code: int
    message: str
    path: str 
    data: Optional[Any] = None
    error_detail: Optional[Any] = None
    timestamp: str

def create_response(
    success: bool, 
    status_code: int, 
    message: str, 
    path: str, 
    data: Any = None, 
    error_detail: Any = None
) -> BaseResponse:
    return BaseResponse(
        success=success,
        status_code=status_code,
        message=message,
        path=path,
        data=data,
        error_detail=error_detail,
        timestamp=datetime.now().isoformat()
    )

@app.exception_handler(HTTPException)
def custom_http_exception_handler(request: Request, exc: HTTPException):
    response_obj = create_response(
        success=False,
        status_code=exc.status_code,
        message=exc.detail,
        path=request.url.path,
        error_detail=exc.detail
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=response_obj.model_dump()
    )

@app.exception_handler(RequestValidationError)
def validation_exception_handler(request: Request, exc: RequestValidationError):
    response_obj = create_response(
        success=False,
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        message="Dữ liệu đầu vào không hợp lệ",
        path=request.url.path,
        error_detail=exc.errors()  
    )
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=response_obj.model_dump()
    )

@app.exception_handler(Exception)
def general_exception_handler(request: Request, exc: Exception):
    response_obj = create_response(
        success=False,
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        message="Đã xảy ra lỗi hệ thống nội bộ",
        path=request.url.path,
        error_detail=str(exc)  
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=response_obj.model_dump()
    )

@app.post("/shipments", status_code=status.HTTP_201_CREATED, response_model=BaseResponse)
def create_shipments(request: Request, tracking_number: str, db: Session = Depends(get_db)):
    try:
        check_existing_shipment = db.query(ShipmentModel).filter(ShipmentModel.tracking_number == tracking_number).first()

        if check_existing_shipment:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Mã vận đơn này đã được khởi tạo trước đó"
            )
        
        new_shipment = ShipmentModel(tracking_number=tracking_number)
        db.add(new_shipment)
        db.commit()
        db.refresh(new_shipment)

        return create_response(
            success=True,
            status_code=status.HTTP_201_CREATED,
            message="Tạo mã vận đơn thành công",
            path=request.url.path,
            data={
                "id": new_shipment.id,
                "tracking_number": new_shipment.tracking_number,
                "status": new_shipment.status
            }
        )
   
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise Exception(e)  

@app.get("/shipments", status_code=status.HTTP_200_OK, response_model=BaseResponse)
def get_shipments(request: Request, db: Session = Depends(get_db)):
    shipments = db.query(ShipmentModel).all()
    
    return create_response(
        success=True,
        status_code=status.HTTP_200_OK,
        message="Lấy danh sách vận đơn thành công",
        path=request.url.path,
        data=shipments
    )