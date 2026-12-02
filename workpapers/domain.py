"""Typed workpaper schemas and a bounded, declarative calculation engine."""
from datetime import date, datetime
from decimal import Decimal, DecimalException, ROUND_HALF_UP, localcontext
import re
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator
from clm.domain import Currency, Label, Model, Short, Text

KINDS = ("text","long_text","integer","decimal","currency","percentage","date","datetime","boolean",
         "status","dropdown","multiple","user","entity","contract","matter","proceeding","document","formula")
REFERENCES = {"user","entity","contract","matter","proceeding","document"}
CURRENCIES = frozenset(Currency.__args__)
OPS = {"field":0,"number":0,"literal":0,"add":2,"subtract":2,"multiply":2,"divide":2,"percent":2,
       "days":2,"eq":2,"gt":2,"if":3,"round":2,"sum":None,"average":None,"min":None,"max":None,"count":None,
       "countif":2,"sumif":3}

class Column(Model):
    key: str = Field(pattern=r"^[a-z][a-z0-9_]{0,30}$")
    label: Label
    kind: Literal[*KINDS]
    description: Short = ""
    required: bool = False
    options: list[Label] = Field(default_factory=list,max_length=30)
    default: object = None
    formula: dict | None = None
    restricted: bool = False

    @model_validator(mode="after")
    def structure(self):
        if (self.kind=="formula")!=(self.formula is not None):
            raise ValueError("formula_required")
        if (self.kind in {"status","dropdown","multiple"})!=bool(self.options) or len(set(self.options))!=len(self.options):
            raise ValueError("invalid_options")
        if self.default is not None:
            if self.kind in REFERENCES|{"formula"}:
                raise ValueError("unsafe_default")
            typed(self,self.default)
        return self

class Sheet(Model):
    title: Label
    category: Short = ""
    description: Text = ""
    visibility: Literal["private","shared","department","entity","organization"] = "private"
    department: UUID | None = None
    columns: list[Column] = Field(min_length=1,max_length=24)

    @model_validator(mode="after")
    def structure(self):
        if (self.visibility=="department")!=(self.department is not None):
            raise ValueError("department_required")
        validate_formulas(self.columns)
        return self

class WriteRow(Model):
    expected: int = Field(0,ge=0)
    data: dict

class Version(Model):
    expected: int = Field(ge=1)
    version: int = Field(ge=1)

class Share(Model):
    user: UUID
    role: Literal["viewer","editor","revoke"]

class Rule(Model):
    field: Short
    operator: Literal["eq","contains","before","after","missing"]
    value: Short = ""

class Order(Model):
    field: Short
    descending: bool = False

class Query(Model):
    search: Short = ""
    filters: list[Rule] = Field(default_factory=list,max_length=12)
    sort: list[Order] = Field(default_factory=list,max_length=4)
    group: Short = ""
    measure: Short = ""
    offset: int = Field(0,ge=0,le=5000)
    limit: int = Field(40,ge=1,le=100)

class View(Model):
    title: Label
    query: Query = Field(default_factory=Query)
    order: list[Short] = Field(default_factory=list,max_length=24)
    hidden: list[Short] = Field(default_factory=list,max_length=24)
    widths: dict[str,int] = Field(default_factory=dict,max_length=24)
    highlight: Short = ""

class Question(Model):
    text: Label

class Export(Model):
    query: Query = Field(default_factory=Query)
    format: Literal["xlsx","pdf"]
    language: Literal["ar","en"] = "en"
    columns: list[Short] = Field(default_factory=list,max_length=24)

def decimal(value):
    if isinstance(value,bool) or not isinstance(value,(str,int,Decimal)):
        raise ValueError("decimal_string_required")
    token=str(value)
    if not re.fullmatch(r"-?\d{1,15}(?:\.\d{1,8})?",token):
        raise ValueError("invalid_decimal")
    return Decimal(token)

def typed(column,value,*,excel=False):
    kind=column.kind
    if value is None or value=="":
        if column.required:
            raise ValueError("required")
        return None
    if kind=="formula":
        raise ValueError("computed_column")
    if kind in {"text","long_text"}:
        if excel and not isinstance(value,(dict,list)):
            value=str(value)
        if not isinstance(value,str) or len(value)>(4000 if kind=="long_text" else 260) or any(ord(c)<32 and c not in "\r\n\t" for c in value):
            raise ValueError("invalid_text")
        return value
    if kind in {"integer","decimal","percentage"}:
        number=decimal(str(value) if excel and isinstance(value,float) else value)
        if kind=="integer" and number!=number.to_integral_value():
            raise ValueError("invalid_integer")
        if kind=="percentage" and not 0<=number<=100:
            raise ValueError("invalid_percentage")
        return int(number) if kind=="integer" else format(number,"f")
    if kind=="currency":
        if isinstance(value,str):
            pieces=value.split()
            value={"currency":pieces[0],"amount":pieces[1]} if len(pieces)==2 else {}
        if not isinstance(value,dict) or set(value)!={"currency","amount"} or value["currency"] not in CURRENCIES:
            raise ValueError("invalid_currency")
        return {"currency":value["currency"],"amount":format(decimal(value["amount"]),"f")}
    if kind=="date":
        return (value.date() if excel and isinstance(value,datetime) else date.fromisoformat(str(value).split("T",1)[0] if excel else str(value))).isoformat()
    if kind=="datetime":
        instant=datetime.fromisoformat(str(value))
        if instant.tzinfo is None:
            raise ValueError("timezone_required")
        return instant.isoformat()
    if kind=="boolean":
        if type(value) is bool:
            return value
        if isinstance(value,str) and value.lower() in {"true","false"}:
            return value.lower()=="true"
        raise ValueError("invalid_boolean")
    if kind in {"dropdown","status"}:
        if value not in column.options:
            raise ValueError("unknown_option")
        return value
    if kind=="multiple":
        values=[part.strip() for part in value.split(",")] if isinstance(value,str) else value
        if not isinstance(values,list) or len(values)>20 or any(entry not in column.options for entry in values):
            raise ValueError("unknown_option")
        return list(dict.fromkeys(values))
    if not isinstance(value,str):
        raise ValueError("invalid_reference")
    parts=value.split("/")
    if len(parts)!=(2 if kind in {"proceeding","document"} else 1):
        raise ValueError("invalid_reference")
    return "/".join(str(UUID(part)) for part in parts)

def normalize(columns,data,*,excel=False):
    accepted={col.key for col in columns if col.kind!="formula"}
    if set(data)-accepted:
        raise ValueError("unknown_or_computed_field")
    values, errors, refs = {}, {}, []
    for col in columns:
        if col.kind=="formula":
            continue
        try:
            value=typed(col,data.get(col.key,col.default),excel=excel)
            values[col.key]=value
            if col.kind in REFERENCES and value:
                refs.append({"kind":col.kind,"value":value})
        except (ValueError,TypeError,DecimalException,AttributeError) as error:
            errors[col.key]=str(error) if isinstance(error,ValueError) else "invalid_value"
    return values,errors,refs

def validate_formulas(columns):
    index={column.key:column for column in columns}
    if len(index)!=len(columns):
        raise ValueError("duplicate_field")
    dependencies={}
    for col in columns:
        if not col.formula:
            continue
        remaining=64
        refs=set()
        def inspect(node,depth=0):
            nonlocal remaining
            remaining-=1
            if remaining<0 or depth>8 or not isinstance(node,dict):
                raise ValueError("formula_limit")
            op=node.get("op")
            if not isinstance(op,str) or op not in OPS:
                raise ValueError("unknown_formula_operation")
            if op=="field":
                name=node.get("name")
                if set(node)!={"op","name"} or not isinstance(name,str) or name not in index:
                    raise ValueError("unknown_formula_field")
                refs.add(name)
                return
            if op in {"number","literal"}:
                if set(node)!={"op","value"}:
                    raise ValueError("invalid_formula_constant")
                if op=="number":
                    decimal(node["value"])
                elif not isinstance(node["value"],(str,bool)) or len(str(node["value"]))>180:
                    raise ValueError("invalid_formula_literal")
                return
            args=node.get("args")
            arity=OPS[op]
            if set(node)!={"op","args"} or not isinstance(args,list) or not 1<=len(args)<=16 or (arity is not None and len(args)!=arity):
                raise ValueError("formula_arity")
            for arg in args:
                inspect(arg,depth+1)
        inspect(col.formula)
        if not col.restricted and any(index[ref].restricted for ref in refs):
            raise ValueError("restricted_formula_dependency")
        dependencies[col.key]=refs
    done=set()
    def visit(key,active):
        if key in active:
            raise ValueError("formula_cycle")
        if key not in done:
            for ref in dependencies.get(key,()):
                visit(ref,active|{key})
            done.add(key)
    for key in dependencies:
        visit(key,set())

def _apply(op,args):
    if op=="count":
        return Decimal(sum(value is not None for value in args))
    if op=="countif":
        return Decimal(args[0] is not None and args[0]==args[1])
    if op=="sumif":
        return args[2] if args[0] is not None and args[0]==args[1] else Decimal(0)
    if any(value is None for value in args):
        return None
    if op in {"eq","gt"}:
        return args[0]==args[1] if op=="eq" else args[0]>args[1]
    if op=="days":
        if not all(type(value) is date for value in args):
            raise ValueError("date_operands_required")
        return Decimal((args[0]-args[1]).days)
    if any(isinstance(value,tuple) for value in args):
        if op not in {"sum","average","min","max","add","subtract"} or not all(isinstance(value,tuple) for value in args):
            raise ValueError("currency_operands_required")
        currencies={value[0] for value in args}
        if len(currencies)!=1:
            raise ValueError("mixed_currencies")
        return args[0][0],_apply(op,[value[1] for value in args])
    if not all(isinstance(value,Decimal) for value in args):
        raise ValueError("numeric_operands_required")
    if op in {"sum","add"}:
        return sum(args,Decimal(0))
    if op=="average":
        return sum(args,Decimal(0))/len(args)
    if op=="min":
        return min(args)
    if op=="max":
        return max(args)
    first,second=args
    if op=="subtract":
        return first-second
    if op=="multiply":
        return first*second
    if op=="divide":
        if second==0:
            raise ValueError("division_by_zero")
        return first/second
    if op=="percent":
        return first*second/100
    if op=="round":
        if second!=int(second) or not 0<=second<=8:
            raise ValueError("rounding_precision")
        return first.quantize(Decimal(1).scaleb(-int(second)),ROUND_HALF_UP)
    raise ValueError("unknown_operation")

def calculate(columns,values):
    """Return safe display values plus explicit per-column errors."""
    indexed={c.key:c for c in columns}
    memo={}
    errors={}
    def get(key):
        if key in memo:
            return memo[key]
        column=indexed[key]
        if column.formula:
            if key in errors:
                raise ValueError("dependency_error")
            try:
                memo[key]=expression(column.formula)
            except (TypeError,ValueError,DecimalException) as exc:
                errors[key]=str(exc) if isinstance(exc,ValueError) else "invalid_operand_or_precision"
                raise ValueError("dependency_error") from exc
        else:
            value=values.get(key)
            if value is not None:
                if column.kind in {"integer","decimal","percentage"}:
                    value=Decimal(str(value))
                elif column.kind=="currency":
                    value=(value["currency"],Decimal(value["amount"]))
                elif column.kind=="date":
                    value=date.fromisoformat(value)
            memo[key]=value
        return memo[key]
    def expression(node):
        op=node["op"]
        if op=="field":
            return get(node["name"])
        if op=="number":
            return decimal(node["value"])
        if op=="literal":
            return node["value"]
        if op=="if":
            condition=expression(node["args"][0])
            if condition is None:
                return None
            if type(condition) is not bool:
                raise ValueError("boolean_condition_required")
            return expression(node["args"][1 if condition else 2])
        return _apply(op,[expression(item) for item in node["args"]])
    with localcontext() as ctx:
        ctx.prec=28
        for key,column in indexed.items():
            if column.formula:
                try:
                    get(key)
                except ValueError:
                    continue
    result={}
    for key,column in indexed.items():
        if not column.formula:
            continue
        value=memo.get(key)
        if isinstance(value,tuple):
            result[key]={"currency":value[0],"amount":format(value[1],"f")}
        elif isinstance(value,Decimal):
            result[key]=format(value,"f")
        elif isinstance(value,date):
            result[key]=value.isoformat()
        else:
            result[key]=value
    return result,errors

def visible_values(columns,data):
    filtered={col.key:data.get(col.key) for col in columns if col.kind!="formula"}
    computed,errors=calculate(columns,filtered)
    return {**filtered,**computed},errors
