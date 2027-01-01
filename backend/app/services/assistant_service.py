"""LangChain + LangGraph + Gemini AI Assistant with HITL approval and private per-user chats."""

import json
import operator
from typing import Annotated, Any, Literal, TypedDict
import uuid

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from app.core.config import settings
from app.core.exceptions import BadRequestError, ForbiddenError, NotFoundError
from app.core.security import AuthenticatedUser
from app.repositories.chat_repository import ChatRepository
from app.schemas.assistant import AssistantResponse, PendingToolApproval
from app.schemas.coconut import CoconutDailyUpdateRequest
from app.schemas.farm import FarmRequest
from app.schemas.labour import (
    LabourAdvanceRequest,
    LabourAttendanceRequest,
    LabourSalaryRequest,
    WorkAssignmentRequest,
)
from app.schemas.vehicle import VehicleExpenseRequest
from app.services.coconut_service import CoconutService
from app.services.farm_service import FarmService
from app.services.labour_service import LabourService
from app.services.report_service import ReportService
from app.services.responsibility_service import ResponsibilityService
from app.services.vehicle_service import VehicleService


WRITE_TOOL_NAMES = {
    "save_my_attendance",
    "save_farm_record",
    "save_coconut_daily_update",
    "save_vehicle_expense",
    "save_work_assignment",
    "save_labour_salary",
    "save_labour_advance",
}

_CHECKPOINTER = MemorySaver()


class AgentState(TypedDict):
    """LangGraph conversation state."""

    messages: Annotated[list[BaseMessage], operator.add]


def _sort_records(
    records: list[dict[str, Any]],
    sort_by: str,
    sort_order: str,
) -> list[dict[str, Any]]:
    reverse = sort_order.strip().lower() != "asc"
    if not records or sort_by not in records[0]:
        return records if reverse else list(reversed(records))
    return sorted(
        records,
        key=lambda item: (item.get(sort_by) is None, str(item.get(sort_by, ""))),
        reverse=reverse,
    )


def _build_user_tools(current_user: AuthenticatedUser, allowed_screens: set[str]) -> list[Any]:
    """Create LangChain tools scoped to the authenticated user and their allowed screens."""
    is_admin = current_user.role == "admin"

    @tool
    def search_and_order_my_work(sort_order: str = "desc", limit: int = 20) -> str:
        """Search and order work assignments for the current user (sort_order: 'asc' or 'desc')."""
        records = LabourService.get_labour_work(current_user.email)
        ordered = _sort_records(records, "work_date", sort_order)[: max(1, min(limit, 50))]
        return json.dumps(ordered, default=str)

    @tool
    def search_and_order_my_attendance(
        status_filter: str = "",
        sort_order: str = "desc",
    ) -> str:
        """Search and order attendance records for the current user."""
        records = LabourService.get_labour_attendance(current_user.email)
        if status_filter.strip():
            target = status_filter.strip().lower()
            records = [r for r in records if str(r.get("status", "")).lower() == target]
        ordered = _sort_records(records, "attendance_date", sort_order)[:30]
        return json.dumps(ordered, default=str)

    @tool
    def search_and_order_my_salaries(
        transaction_type: str = "",
        sort_order: str = "desc",
    ) -> str:
        """Search and order salary records for the current user (transaction_type: Credited/Debited)."""
        records = LabourService.get_labour_salary(current_user.email)
        if transaction_type.strip():
            target = transaction_type.strip().lower()
            records = [
                r for r in records if str(r.get("transaction_type", "")).lower() == target
            ]
        ordered = _sort_records(records, "payment_date", sort_order)[:30]
        return json.dumps(ordered, default=str)

    @tool
    def search_and_order_my_advances(sort_order: str = "desc") -> str:
        """Search and order advance records for the current user."""
        records = LabourService.get_labour_advances(current_user.email)
        ordered = _sort_records(records, "advance_date", sort_order)[:30]
        return json.dumps(ordered, default=str)

    @tool
    def save_my_attendance(
        attendance_date: str,
        work_type: str,
        status: str = "Present",
    ) -> str:
        """Save attendance for the current user. Requires HITL approval before saving."""
        payload = LabourAttendanceRequest(
            email=current_user.email,
            attendance_date=attendance_date,
            work_type=work_type,  # type: ignore[arg-type]
            status=status,  # type: ignore[arg-type]
        )
        return json.dumps(LabourService.save_attendance(payload))

    tools: list[Any] = [
        search_and_order_my_work,
        search_and_order_my_attendance,
        search_and_order_my_salaries,
        search_and_order_my_advances,
        save_my_attendance,
    ]

    if is_admin or "farms" in allowed_screens:
        @tool
        def search_and_order_farms(
            query: str = "",
            sort_by: str = "id",
            sort_order: str = "desc",
        ) -> str:
            """Search and order plantation farms by name, owner, or place."""
            records = FarmService.list_farms()
            if query.strip():
                q = query.strip().lower()
                records = [
                    r
                    for r in records
                    if q in str(r.get("farm_name", "")).lower()
                    or q in str(r.get("owner_name", "")).lower()
                    or q in str(r.get("place", "")).lower()
                ]
            ordered = _sort_records(records, sort_by, sort_order)[:30]
            return json.dumps(ordered, default=str)

        @tool
        def save_farm_record(
            farm_name: str,
            owner_name: str,
            advance_amount: float,
            advance_date: str,
            place: str = "",
        ) -> str:
            """Create a new farm record. Requires HITL approval before saving."""
            payload = FarmRequest(
                farm_name=farm_name,
                owner_name=owner_name,
                place=place,
                advance_amount=advance_amount,
                advance_date=advance_date,
            )
            return json.dumps(FarmService.add_farm(payload))

        tools.extend([search_and_order_farms, save_farm_record])

    if is_admin or "vehicles" in allowed_screens:
        @tool
        def search_and_order_vehicles(query: str = "", sort_order: str = "desc") -> str:
            """Search and order vehicles by name, number, or owner."""
            records = VehicleService.list_vehicles()
            if query.strip():
                q = query.strip().lower()
                records = [
                    r
                    for r in records
                    if q in str(r.get("vehicle_name", "")).lower()
                    or q in str(r.get("vehicle_number", "")).lower()
                    or q in str(r.get("owner_name", "")).lower()
                ]
            ordered = _sort_records(records, "id", sort_order)[:30]
            return json.dumps(ordered, default=str)

        @tool
        def save_vehicle_expense(
            vehicle_id: int,
            expense_date: str,
            expense_amount: float,
        ) -> str:
            """Save a vehicle expense record. Requires HITL approval before saving."""
            payload = VehicleExpenseRequest(
                vehicle_id=vehicle_id,
                expense_date=expense_date,
                expense_amount=expense_amount,
            )
            return json.dumps(VehicleService.add_expense(payload))

        tools.extend([search_and_order_vehicles, save_vehicle_expense])

    if is_admin or "coconut_updates" in allowed_screens:
        @tool
        def search_and_order_coconut_updates(
            sort_by: str = "update_date",
            sort_order: str = "desc",
        ) -> str:
            """Search and order daily coconut market and profit updates."""
            records = CoconutService.list_daily_updates()
            ordered = _sort_records(records, sort_by, sort_order)[:30]
            return json.dumps(ordered, default=str)

        @tool
        def save_coconut_daily_update(
            update_date: str,
            coconut_amount: float,
            daily_expense: float,
            market_amount: float,
        ) -> str:
            """Save a coconut daily update. Requires HITL approval before saving."""
            payload = CoconutDailyUpdateRequest(
                update_date=update_date,
                coconut_amount=coconut_amount,
                daily_expense=daily_expense,
                market_amount=market_amount,
            )
            return json.dumps(CoconutService.add_daily_update(payload))

        tools.extend([search_and_order_coconut_updates, save_coconut_daily_update])

    if is_admin or "labours" in allowed_screens:
        @tool
        def search_and_order_labours(query: str = "", sort_order: str = "desc") -> str:
            """Search and order registered users by name, email, or phone."""
            records = LabourService.list_labours()
            if query.strip():
                q = query.strip().lower()
                records = [
                    r
                    for r in records
                    if q in str(r.get("name", "")).lower()
                    or q in str(r.get("email", "")).lower()
                    or q in str(r.get("phone", "")).lower()
                ]
            ordered = _sort_records(records, "id", sort_order)[:30]
            return json.dumps(ordered, default=str)

        tools.append(search_and_order_labours)

    if is_admin or "work_assignments" in allowed_screens:
        @tool
        def save_work_assignment(
            labour_email: str,
            work_type: str,
            work_date: str,
            location: str = "",
        ) -> str:
            """Assign work to a user. Requires HITL approval before saving."""
            payload = WorkAssignmentRequest(
                email=labour_email,
                work_type=work_type,  # type: ignore[arg-type]
                work_date=work_date,
                location=location,
            )
            return json.dumps(LabourService.assign_work(payload))

        tools.append(save_work_assignment)

    if is_admin or "payments" in allowed_screens:
        @tool
        def save_labour_salary(
            labour_email: str,
            amount: float,
            payment_date: str,
            transaction_type: str = "Credited",
            status: str = "Paid",
            note: str = "",
        ) -> str:
            """Save a salary transaction. Requires HITL approval before saving."""
            payload = LabourSalaryRequest(
                email=labour_email,
                amount=amount,
                payment_date=payment_date,
                status=status,
                transaction_type=transaction_type,
                note=note,
            )
            return json.dumps(LabourService.add_salary(payload))

        tools.append(save_labour_salary)

    if is_admin or "advances" in allowed_screens:
        @tool
        def save_labour_advance(
            labour_email: str,
            amount: float,
            advance_date: str,
            advance_time: str = "09:00",
            note: str = "",
        ) -> str:
            """Save an advance record. Requires HITL approval before saving."""
            target_email = labour_email if is_admin else current_user.email
            payload = LabourAdvanceRequest(
                email=target_email,
                amount=amount,
                advance_date=advance_date,
                advance_time=advance_time,
                note=note,
            )
            return json.dumps(LabourService.add_advance(payload))

        tools.append(save_labour_advance)

    if is_admin or "reports" in allowed_screens:
        @tool
        def get_plantation_summary_report() -> str:
            """Fetch the plantation summary report."""
            return ReportService.get_admin_reports().model_dump_json()

        tools.append(get_plantation_summary_report)

    return tools


def _build_hitl_graph(tools: list[Any]):
    """Compile a LangGraph agent with a Human-in-the-Loop approval gate for write tools."""
    if not settings.GEMINI_API_KEY:
        raise BadRequestError(
            "GEMINI_API_KEY is not configured. Add it to your .env file to use the AI Assistant."
        )

    llm = ChatGoogleGenerativeAI(
        model=settings.GEMINI_MODEL,
        google_api_key=settings.GEMINI_API_KEY,
        temperature=0.2,
    ).bind_tools(tools)

    tools_by_name = {t.name: t for t in tools}

    def agent_node(state: AgentState) -> dict[str, Any]:
        response = llm.invoke(state["messages"])
        return {"messages": [response]}

    def route_after_agent(
        state: AgentState,
    ) -> Literal["human_approval", "tools", "__end__"]:
        last_message = state["messages"][-1]
        tool_calls = getattr(last_message, "tool_calls", None) or []
        if not tool_calls:
            return "__end__"
        if any(tc["name"] in WRITE_TOOL_NAMES for tc in tool_calls):
            return "human_approval"
        return "tools"

    def human_approval_node(
        state: AgentState,
    ) -> Command[Literal["tools", "agent"]]:
        last_message = state["messages"][-1]
        tool_calls = getattr(last_message, "tool_calls", None) or []
        pending = [
            {
                "tool_call_id": tc["id"],
                "tool_name": tc["name"],
                "arguments": tc["args"],
                "summary": f"Save data via {tc['name']} with {json.dumps(tc['args'])}",
            }
            for tc in tool_calls
            if tc["name"] in WRITE_TOOL_NAMES
        ]

        decision = interrupt({"pending_approvals": pending})
        approved = bool(decision.get("approved", False)) if isinstance(decision, dict) else False
        reason = (
            str(decision.get("reason", "")).strip()
            if isinstance(decision, dict)
            else ""
        )

        if approved:
            return Command(goto="tools")

        rejection_messages = [
            ToolMessage(
                content=f"Rejected by user before saving. {reason}".strip(),
                tool_call_id=tc["id"],
                name=tc["name"],
            )
            for tc in tool_calls
        ]
        return Command(goto="agent", update={"messages": rejection_messages})

    def tools_node(state: AgentState) -> dict[str, Any]:
        last_message = state["messages"][-1]
        tool_calls = getattr(last_message, "tool_calls", None) or []
        outputs: list[ToolMessage] = []
        for tc in tool_calls:
            tool_fn = tools_by_name.get(tc["name"])
            if tool_fn is None:
                result = f"Tool '{tc['name']}' is not available for your role."
            else:
                try:
                    result = str(tool_fn.invoke(tc["args"]))
                except Exception as exc:
                    result = f"Error executing {tc['name']}: {exc}"
            outputs.append(
                ToolMessage(
                    content=result,
                    tool_call_id=tc["id"],
                    name=tc["name"],
                )
            )
        return {"messages": outputs}

    builder = StateGraph(AgentState)
    builder.add_node("agent", agent_node)
    builder.add_node("human_approval", human_approval_node)
    builder.add_node("tools", tools_node)

    builder.add_edge(START, "agent")
    builder.add_conditional_edges("agent", route_after_agent)
    builder.add_edge("tools", "agent")

    return builder.compile(checkpointer=_CHECKPOINTER)


def _format_graph_result(result: dict[str, Any], thread_id: str) -> AssistantResponse:
    """Convert LangGraph output (completed or interrupted) into an AssistantResponse."""
    interrupts = result.get("__interrupt__")
    if interrupts:
        payload = interrupts[0].value if hasattr(interrupts[0], "value") else interrupts[0]
        raw_pending = payload.get("pending_approvals", []) if isinstance(payload, dict) else []
        pending_items = [PendingToolApproval(**item) for item in raw_pending]
        return AssistantResponse(
            status="approval_required",
            thread_id=thread_id,
            reply="Please review and approve the following data-entry action before saving.",
            pending_approvals=pending_items,
        )

    messages = result.get("messages", [])
    reply_text = "Done."
    for msg in reversed(messages):
        if isinstance(msg, AIMessage) and msg.content:
            reply_text = (
                msg.content
                if isinstance(msg.content, str)
                else "\n".join(
                    str(part.get("text", part)) if isinstance(part, dict) else str(part)
                    for part in msg.content
                )
            )
            break

    return AssistantResponse(
        status="completed",
        thread_id=thread_id,
        reply=reply_text,
        pending_approvals=[],
    )


class AssistantService:
    """Coordinates private user-scoped LangGraph assistant execution and HITL approvals."""

    @staticmethod
    def _owner_role(role: str) -> str:
        return "admin" if role == "admin" else "user"

    @classmethod
    def _assert_thread_ownership(
        cls,
        thread_id: str,
        current_user: AuthenticatedUser,
    ) -> dict[str, Any]:
        thread = ChatRepository.get_thread(thread_id)
        if thread is None:
            raise NotFoundError("Chat thread not found")
        owner_role = cls._owner_role(current_user.role)
        if int(thread["user_id"]) != current_user.id or thread["user_role"] != owner_role:
            raise ForbiddenError("You do not have permission to access this chat thread")
        return thread

    @classmethod
    def list_threads(cls, current_user: AuthenticatedUser) -> list[dict[str, Any]]:
        return ChatRepository.list_threads_for_user(
            current_user.id, cls._owner_role(current_user.role)
        )

    @classmethod
    def get_thread_messages(
        cls,
        current_user: AuthenticatedUser,
        thread_id: str,
    ) -> list[dict[str, Any]]:
        cls._assert_thread_ownership(thread_id, current_user)
        return ChatRepository.list_messages(thread_id)

    @classmethod
    def chat(
        cls,
        current_user: AuthenticatedUser,
        message: str,
        thread_id: str | None = None,
    ) -> AssistantResponse:
        owner_role = cls._owner_role(current_user.role)
        if thread_id:
            existing = ChatRepository.get_thread(thread_id)
            if existing is not None:
                cls._assert_thread_ownership(thread_id, current_user)
                resolved_thread_id = thread_id
            else:
                raise NotFoundError("Chat thread not found")
        else:
            resolved_thread_id = f"{owner_role}-{current_user.id}-{uuid.uuid4().hex[:12]}"
            ChatRepository.create_thread(
                thread_id=resolved_thread_id,
                user_id=current_user.id,
                user_role=owner_role,
                title=message.strip()[:60] or "New Chat",
            )

        allowed_screens = set(
            ResponsibilityService.get_allowed_screens_for_user(
                current_user.role, current_user.email
            )
        )
        tools = _build_user_tools(current_user, allowed_screens)
        graph = _build_hitl_graph(tools)
        config = {"configurable": {"thread_id": resolved_thread_id}}

        system_prompt = (
            "You are the Monkey Coconut Plantation Management AI Assistant. "
            f"Current user: {current_user.name} ({current_user.email}), role={owner_role}. "
            f"Allowed screens: {sorted(allowed_screens)}. "
            "Use the provided search/order tools to answer queries accurately, and use save tools "
            "when the user asks to record or enter data (write tools pause for human approval)."
        )

        snapshot = graph.get_state(config)
        input_messages: list[BaseMessage] = []
        if not snapshot.values.get("messages"):
            input_messages.append(SystemMessage(content=system_prompt))
        input_messages.append(HumanMessage(content=message))

        ChatRepository.add_message(resolved_thread_id, "user", message)
        result = graph.invoke({"messages": input_messages}, config=config)
        formatted = _format_graph_result(result, resolved_thread_id)
        ChatRepository.add_message(resolved_thread_id, "assistant", formatted.reply)
        return formatted

    @classmethod
    def approve(
        cls,
        current_user: AuthenticatedUser,
        thread_id: str,
        approved: bool,
        reason: str = "",
    ) -> AssistantResponse:
        cls._assert_thread_ownership(thread_id, current_user)
        allowed_screens = set(
            ResponsibilityService.get_allowed_screens_for_user(
                current_user.role, current_user.email
            )
        )
        tools = _build_user_tools(current_user, allowed_screens)
        graph = _build_hitl_graph(tools)
        config = {"configurable": {"thread_id": thread_id}}

        result = graph.invoke(
            Command(resume={"approved": approved, "reason": reason}),
            config=config,
        )
        formatted = _format_graph_result(result, thread_id)
        ChatRepository.add_message(thread_id, "assistant", formatted.reply)
        return formatted
